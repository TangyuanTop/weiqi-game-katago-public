# -*- coding: utf-8 -*-
"""katago_engine.py —— 通过 GTP 协议调用本机 KataGo

KataGo 的 GTP 模式常驻为子进程，界面每走一手前把整个棋局重放到引擎，
再做一次 genmove。这样不依赖 Codex 会话或 MCP，普通双人对弈/人机对弈都能用。

默认路径可以用环境变量覆盖：
    KATAGO_EXE
    KATAGO_MODEL
    KATAGO_CONFIG

也可以在构造函数里显式传入路径。
"""

from __future__ import annotations

import os
import queue
import re
import subprocess
import threading
import time

from goboard import BLACK, WHITE

ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULT_KATAGO = r"E:\katago\katago.exe"
DEFAULT_MODEL = r"E:\katago\models\kata1-b18c384nbt-s9131461376-d4087399203.bin.gz"
DEFAULT_CONFIG = r"E:\katago\default_gtp.cfg"

COLS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"


class KataGoError(RuntimeError):
    """KataGo 无法启动、退出或返回了错误。"""


def gtp_to_pos(text, size=19):
    """GTP 坐标（如 Q16 / pass）-> 本程序的点索引；pass 返回 -1。"""
    text = str(text).strip().upper()
    if text in ("PASS", "RESIGN"):
        return -1
    m = re.fullmatch(r"([A-HJ-Z])(\d{1,2})", text)
    if not m:
        raise KataGoError("KataGo 返回了无法识别的坐标：%s" % text)
    x = COLS.index(m.group(1)) + 1
    y = int(m.group(2))
    if not (1 <= x <= size and 1 <= y <= size):
        raise KataGoError("KataGo 坐标超出棋盘：%s" % text)
    return y * (size + 2) + x


def pos_to_gtp(pos, board):
    """本程序的点索引 -> GTP 坐标。"""
    if pos < 0:
        return "pass"
    x, y = board.xy(pos)
    return "%s%d" % (COLS[x - 1], y)


class KataGoEngine:
    """常驻的 KataGo GTP 引擎。线程安全由调用方串行化。"""

    def __init__(self, exe=None, model=None, config=None, visits=1200,
                 timeout=90.0):
        self.exe = exe or os.environ.get("KATAGO_EXE", DEFAULT_KATAGO)
        self.model = model or os.environ.get("KATAGO_MODEL", DEFAULT_MODEL)
        self.config = config or os.environ.get("KATAGO_CONFIG", DEFAULT_CONFIG)
        self.visits = int(visits)
        self.timeout = float(timeout)
        self.process = None
        # start()/stop() 会从 genmove() 的临界区里再次进入，
        # 所以这里必须用可重入锁。
        self._lock = threading.RLock()
        self._out_queue = None
        self._reader = None
        self.last_error = ""
        self._log_path = os.path.join(ROOT, "katago_engine.log")

    # ------------------------------------------------------------------
    # 进程与协议
    # ------------------------------------------------------------------
    @property
    def available(self):
        return os.path.isfile(self.exe) and os.path.isfile(self.model) and \
            os.path.isfile(self.config)

    def environment_hint(self):
        return ("KataGo 未找到。\n"
                "可执行文件：%s\n模型：%s\n配置：%s\n"
                "可以设置环境变量 KATAGO_EXE / KATAGO_MODEL / "
                "KATAGO_CONFIG 指向自己的文件。" %
                (self.exe, self.model, self.config))

    def start(self):
        with self._lock:
            if self.process is not None and self.process.poll() is None:
                if getattr(self, "_running_visits", None) == self.visits:
                    return
                self._shutdown_locked()
            if not self.available:
                raise KataGoError(self.environment_hint())
            cmd = [self.exe, "gtp", "-model", self.model, "-config", self.config,
                   "-override-config", "maxVisits=%d" % self.visits]
            try:
                self.process = subprocess.Popen(
                    cmd,
                    cwd=os.path.dirname(self.exe) or None,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                )
            except OSError as exc:
                raise KataGoError("无法启动 KataGo：%s" % exc) from exc
            self._out_queue = queue.Queue()
            self._reader = threading.Thread(target=self._read_stdout,
                                            daemon=True)
            self._reader.start()
            try:
                self._command("name", timeout=max(30.0, self.timeout))
            except Exception:
                self.stop()
                raise
            self._running_visits = self.visits
            self.last_error = ""

    def _read_stdout(self):
        """后台读管道，让 _command 能落实真正的超时。"""
        process = self.process
        out = self._out_queue
        try:
            while process is not None and process.stdout is not None:
                line = process.stdout.readline()
                if line == "":
                    break
                out.put(line)
        finally:
            out.put(None)

    def _command(self, command, timeout=None):
        if self.process is None or self.process.poll() is not None:
            raise KataGoError("KataGo 进程没有运行")
        timeout = timeout or self.timeout
        try:
            self.process.stdin.write(command + "\n")
            self.process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise KataGoError("KataGo 输入管道断开：%s" % exc) from exc

        started = time.time()
        lines = []
        header = False
        while True:
            remaining = timeout - (time.time() - started)
            if remaining <= 0:
                self.stop()
                raise KataGoError("KataGo 超过 %.0f 秒没有响应" % timeout)
            try:
                line = self._out_queue.get(timeout=remaining)
            except queue.Empty:
                self.stop()
                raise KataGoError("KataGo 超过 %.0f 秒没有响应" % timeout)
            if line is None:
                raise KataGoError("KataGo 意外退出（%s）" % command)
            line = line.rstrip("\r\n")
            if not header:
                if line.startswith("?"):
                    raise KataGoError(line)
                if line.startswith("="):
                    header = True
                    rest = line[1:].strip()
                    if rest:
                        lines.append(rest)
                continue
            if line == "":
                break
            lines.append(line)
        return lines

    def stop(self):
        with self._lock:
            self._shutdown_locked()

    def _shutdown_locked(self):
        p = self.process
        self.process = None
        self._out_queue = None
        self._running_visits = None
        if p is None:
            return
        try:
            p.stdin.write("quit\n")
            p.stdin.flush()
            p.wait(timeout=3)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # 对局接口
    # ------------------------------------------------------------------
    def _sync(self, board):
        """棋盘大小、贴目、历史全部重放，确保无状态偏差。"""
        self._command("boardsize %d" % board.size)
        self._command("clear_board")
        self._command("komi %g" % board.komi)
        self._command("kata-set-rules chinese")
        for rec in board.history:
            color = "B" if rec["color"] == BLACK else "W"
            self._command("play %s %s" % (color, pos_to_gtp(rec["pos"], board)))

    @staticmethod
    def _parse_analyze(lines, board):
        moves = []
        for line in lines:
            if not line.startswith("info "):
                continue
            # KataGo 可能把多个 "info move ..." 记录放在同一行，
            # 不能只按最后一个 move 字段取值。
            chunks = re.findall(
                r"(?:^|\s)info\s+move\s+(\S+)\s+(.*?)(?=\s+info\s+move\s+|$)",
                line,
            )
            for move_text, body in chunks:
                fields = {}
                for key, value in re.findall(r"(\w+) (\S+)", body):
                    fields[key] = value
                # KataGo 的 GTP 扩展会把旋转/镜像后的同一手也列出来，
                # 界面上只保留原始着法，避免候选列表被对称着法刷满。
                if "isSymmetryOf" in fields:
                    continue
                pv = []
                for token in fields.get("pv", "").split():
                    try:
                        pv.append(gtp_to_pos(token, board.size))
                    except KataGoError:
                        pass
                try:
                    move = gtp_to_pos(move_text, board.size)
                except KataGoError:
                    continue
                try:
                    wr = float(fields.get("winrate", "nan"))
                    lead = float(fields.get("scoreLead", "nan"))
                    visits = int(float(fields.get("visits", "0")))
                except ValueError:
                    wr, lead, visits = float("nan"), float("nan"), 0
                moves.append({
                    "move": move,
                    "move_gtp": move_text.upper(),
                    "visits": visits,
                    "winrate": wr,
                    "score_lead": lead,
                    "pv": pv,
                    "order": int(float(fields.get("order", len(moves)))),
                })
        moves.sort(key=lambda item: item["order"])
        return moves

    def genmove(self, board, color):
        """让 KataGo 在 board 当前局面下执 color 走一手。"""
        with self._lock:
            self.start()
            t0 = time.time()
            self._sync(board)
            tag = "W" if color == WHITE else "B"
            lines = self._command("kata-genmove_analyze %s %d" %
                                  (tag, self.visits))
            play_line = next((x for x in lines if x.startswith("play ")), "")
            if not play_line:
                raise KataGoError("KataGo 没有返回 play 着法")
            raw = play_line[5:].strip()
            if raw.lower() == "resign":
                return {
                    "move": -1,
                    "resign": True,
                    "rank": [],
                    "elapsed": time.time() - t0,
                    "engine": "KataGo",
                }
            move = gtp_to_pos(raw, board.size)
            rank = self._parse_analyze(lines, board)
            # kata-genmove_analyze 的最终着法已由 KataGo 选好；
            # 分析列表里再找一手作为界面展示。
            chosen = next((x for x in rank if x["move"] == move), None)
            best = rank[0] if rank else None
            return {
                "move": move,
                "move_gtp": raw.upper(),
                "rank": [(x["move"], x["visits"], x["winrate"],
                          x["score_lead"], x["pv"]) for x in rank[:5]],
                "winrate": chosen["winrate"] if chosen else (
                    best["winrate"] if best else float("nan")),
                "score_lead": chosen["score_lead"] if chosen else (
                    best["score_lead"] if best else float("nan")),
                "visits": chosen["visits"] if chosen else (
                    best["visits"] if best else 0),
                "pv": chosen["pv"] if chosen else (best["pv"] if best else []),
                "elapsed": time.time() - t0,
                "engine": "KataGo",
            }

    def search(self, board):
        """与 MCTS/AlphaBeta 对齐的接口。"""
        return self.genmove(board, board.to_move)

    def abort(self):
        """立即终止进程，供窗口关闭时使用，不等待正在执行的分析。"""
        p = self.process
        self.process = None
        if p is not None:
            try:
                p.kill()
            except Exception:
                pass

