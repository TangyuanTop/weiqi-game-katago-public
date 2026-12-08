# -*- coding: utf-8 -*-
"""gui.py —— 基于 tkinter 的围棋对局界面

界面组成：
    * 左侧：棋盘画布（落子、预览、最后一手标记、手数、合法点提示）；
    * 右侧：对局设置、功能按钮、局面信息、AI 搜索分析面板；
    * AI 在后台线程中思考，主线程通过队列取回结果，界面不会卡死。
"""

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from goboard import Board, BLACK, WHITE, EMPTY
from ai_mcts import MCTS
from ai_alphabeta import AlphaBeta, ENGINE_VERSION
from katago_engine import KataGoEngine, KataGoError
import aitactics
import referee
import opening
import sgf

try:
    import render
except Exception:            # 没有 Pillow 时仍可正常对局
    render = None

BG = "#1e1f24"
PANEL_BG = "#2a2b31"
CARD_BG = "#232429"
TEXT = "#e8e8ea"
SUBTEXT = "#9ea2ab"
ACCENT = "#f0c674"
WOOD = "#E2B96B"
COLS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"
STARS = {
    9: [(3, 3), (3, 7), (7, 3), (7, 7), (5, 5)],
    13: [(4, 4), (4, 10), (10, 4), (10, 10), (7, 7)],
    19: [(4, 4), (4, 10), (4, 16), (10, 4), (10, 10), (10, 16),
         (16, 4), (16, 10), (16, 16)],
}


class GoGUI:
    CANVAS = 680
    MARGIN = 64

    def __init__(self, root):
        self.root = root
        self.root.title("围棋博弈程序 · KataGo / MCTS / α-β 剪枝")
        self.root.geometry("1100x1010")
        self.root.minsize(1040, 960)
        self.root.configure(bg=BG)

        self.size_var = tk.StringVar(value="19 路")
        self.human_var = tk.StringVar(value="黑棋")
        self.engine_var = tk.StringVar(value="KataGo 神经网络")
        self.time_var = tk.StringVar(value="均衡 3000")
        self.show_legal_var = tk.BooleanVar(value=False)
        self.show_num_var = tk.BooleanVar(value=False)

        self.board_size = 19
        self.board = Board(19)
        self.human_color = BLACK
        self.ai_color = WHITE
        self.game_over = False
        self.ai_thinking = False
        self.hover = -1
        self.generation = 0
        self.result_queue = queue.Queue()
        self.cell = (self.CANVAS - 2 * self.MARGIN) / (self.board_size - 1)
        self.last_analysis = ""
        self.katago_lock = threading.Lock()
        self.katago = None

        self._build_ui()
        self.new_game()

    # ==================================================================
    # 界面搭建
    # ==================================================================
    def _build_ui(self):
        wrap = tk.Frame(self.root, bg=BG)
        wrap.pack(fill="both", expand=True, padx=14, pady=12)

        self.canvas = tk.Canvas(wrap, width=self.CANVAS, height=self.CANVAS,
                                bg=BG, highlightthickness=0)
        self.canvas.pack(side="left", anchor="n")
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", self.on_leave)

        right = tk.Frame(wrap, bg=PANEL_BG, width=330)
        right.pack(side="right", fill="y", padx=(16, 0))
        right.pack_propagate(False)

        tk.Label(right, text="围棋 AI 博弈程序", bg=PANEL_BG, fg=TEXT,
                 font=("Microsoft YaHei", 15, "bold")).pack(anchor="w", padx=18, pady=(16, 0))
        tk.Label(right, text="Python · 中国规则数子法 · 贴 7.5 目", bg=PANEL_BG, fg=SUBTEXT,
                 font=("Microsoft YaHei", 9)).pack(anchor="w", padx=18, pady=(2, 0))
        tk.Frame(right, bg="#3a3c44", height=1).pack(fill="x", padx=18, pady=12)

        setting = tk.Frame(right, bg=PANEL_BG)
        setting.pack(fill="x", padx=18)
        setting.grid_columnconfigure(1, weight=1)
        self._option_row(setting, 0, "棋盘", self.size_var,
                         ["19 路"])
        self._option_row(setting, 1, "执子", self.human_var, ["黑棋", "白棋"], self.change_side)
        self._option_row(setting, 2, "引擎", self.engine_var,
                         ["KataGo 神经网络", "MCTS 蒙特卡洛", "α-β 极小极大"])
        self._option_row(setting, 3, "思考", self.time_var,
                         ["快速 800", "均衡 3000", "深入 10000", "极限 30000"])

        btns = tk.Frame(right, bg=PANEL_BG)
        btns.pack(fill="x", padx=18, pady=(14, 0))
        specs = [("新对局", self.new_game), ("悔棋", self.undo),
                 ("停一手", self.human_pass), ("认输", self.resign),
                 ("形势判断", self.count), ("保存棋谱", self.save_sgf),
                 ("载入棋谱", self.load_sgf), ("导出图片", self.save_image),
                 ("结束棋局", self.request_end)]
        for i, (text, cmd) in enumerate(specs):
            tk.Button(btns, text=text, command=cmd, bg="#3a3c45", fg=TEXT,
                      activebackground="#4d505a", activeforeground="white",
                      relief="flat", bd=0, height=1, cursor="hand2",
                      font=("Microsoft YaHei", 9)).grid(
                row=i // 2, column=i % 2, sticky="ew", padx=3, pady=3)
        btns.grid_columnconfigure(0, weight=1)
        btns.grid_columnconfigure(1, weight=1)
        tk.Button(btns, text="重置引擎", command=self.restart_katago,
                  bg="#34363e", fg=SUBTEXT, activebackground="#4d505a",
                  activeforeground="white", relief="flat", bd=0, height=1,
                  cursor="hand2", font=("Microsoft YaHei", 8)).grid(
            row=5, column=0, columnspan=2, sticky="ew", padx=3, pady=(3, 0))

        opts = tk.Frame(right, bg=PANEL_BG)
        opts.pack(fill="x", padx=16, pady=(8, 0))
        for text, var in (("合法着法", self.show_legal_var), ("显示手数", self.show_num_var)):
            tk.Checkbutton(opts, text=text, variable=var, command=self.redraw,
                           bg=PANEL_BG, fg=SUBTEXT, selectcolor="#3a3c45",
                           activebackground=PANEL_BG, activeforeground=TEXT,
                           font=("Microsoft YaHei", 9), bd=0, highlightthickness=0,
                           anchor="w").pack(side="left", padx=(2, 14))

        self.info_var = tk.StringVar()
        tk.Label(right, textvariable=self.info_var, bg=CARD_BG, fg=TEXT, justify="left",
                 anchor="w", font=("Microsoft YaHei", 9), padx=12, pady=8).pack(
            fill="x", padx=18, pady=(12, 0))

        self.status_var = tk.StringVar(value="准备开始")
        tk.Label(right, textvariable=self.status_var, bg=PANEL_BG, fg=ACCENT,
                 font=("Microsoft YaHei", 9), anchor="w", justify="left",
                 wraplength=300).pack(side="bottom", fill="x", padx=18, pady=12)

        tk.Label(right, text="AI 候选着法分析", bg=PANEL_BG, fg=SUBTEXT,
                 font=("Microsoft YaHei", 9)).pack(anchor="w", padx=18, pady=(10, 2))
        self.analysis = tk.Text(right, height=5, width=1, bg=CARD_BG, fg=TEXT,
                                relief="flat",
                                font=("Microsoft YaHei", 9), padx=10, pady=8,
                                state="disabled", wrap="none", bd=0,
                                highlightthickness=0, spacing1=1, spacing3=1)
        self.analysis.pack(fill="x", padx=18)

    def _option_row(self, parent, row, text, var, values, command=None):
        tk.Label(parent, text=text, bg=PANEL_BG, fg=SUBTEXT,
                 font=("Microsoft YaHei", 9)).grid(row=row, column=0, sticky="w", pady=4)
        callback = None
        if command:
            callback = lambda _v: command()
        elif text == "引擎":
            callback = lambda _v: self.update_info()
        om = tk.OptionMenu(parent, var, *values,
                           command=callback)
        om.config(bg="#34363e", fg=TEXT, activebackground="#42454f",
                  activeforeground="white", relief="flat", highlightthickness=0,
                  width=13, anchor="w", font=("Microsoft YaHei", 9), bd=0)
        om["menu"].config(bg="#34363e", fg=TEXT, activebackground="#4d505a",
                          activeforeground="white", font=("Microsoft YaHei", 9))
        om.grid(row=row, column=1, sticky="ew", pady=4)

    # ==================================================================
    # 对局流程
    # ==================================================================
    def request_end(self):
        """规则：一方提出结束棋局，须经另一方确认后才能数子。"""
        if self.game_over:
            return
        if not messagebox.askyesno(
                "结束棋局",
                "按《围棋简明规则》：一方提出结束，须经另一方确认。\n"
                "现在向对手（AI）请求结束本局吗？"):
            return
        messagebox.showinfo(
            "对方确认",
            "对手（AI）已同意结束，双方确认着子完毕。\n系统开始自动标注死子并数子。")
        self.finish_game("双方确认结束")

    def new_game(self):
        size = 19                       # 国赛围棋项目固定 19 路
        self.board_size = size
        self.board = Board(size)
        self.human_color = BLACK if self.human_var.get().startswith("黑") else WHITE
        self.ai_color = WHITE if self.human_color == BLACK else BLACK
        self.cell = (self.CANVAS - 2 * self.MARGIN) / (size - 1)
        self.generation += 1
        self.ai_thinking = False
        self.game_over = False
        self.dead = set()
        self.hover = -1
        self.last_analysis = ""
        self.set_analysis("")
        self.redraw()
        self.update_info()
        self.status_var.set("新对局：你执%s，AI 执%s"
                            % ("黑" if self.human_color == BLACK else "白",
                               "黑" if self.ai_color == BLACK else "白"))
        if self.board.to_move == self.ai_color:
            self.root.after(400, self.start_ai)

    def change_size(self):
        """棋盘固定 19 路（国赛口径），此入口只用于重新开局。"""
        if self.board.history and not messagebox.askyesno("重新开局", "确定重新开始吗？"):
            return
        self.new_game()

    def change_side(self):
        if self.board.history and not messagebox.askyesno("重新开局", "交换先后手会重新开始，确定吗？"):
            self.human_var.set("黑棋" if self.human_color == BLACK else "白棋")
            return
        self.new_game()

    def on_click(self, event):
        if self.game_over or self.ai_thinking:
            return
        if self.board.to_move != self.human_color:
            return
        pos = self.event_to_pos(event.x, event.y)
        if pos < 0:
            return
        if not self.board.is_legal(self.human_color, pos):
            self.status_var.set("这里不能落子：已有棋子 / 自杀 / 劫争禁着点")
            return
        if self.board.is_repetition(self.human_color, pos):
            self.status_var.set("这里不能落子：会造成全局同形重复")
            return
        self.apply_move(pos)

    def apply_move(self, pos):
        color = self.board.to_move
        ok, cap = self.board.play(color, pos)
        if not ok:
            return
        self.hover = -1
        self.redraw()
        self.update_info()
        name = self.pos_name(pos)
        if cap:
            self.status_var.set("%s 落子 %s，提掉对方 %d 子" % ("你" if color == self.human_color else "AI", name, cap))
        else:
            self.status_var.set("%s 落子 %s" % ("你" if color == self.human_color else "AI", name))
        if self.board.finished:
            self.finish_game()
        elif self.board.to_move == self.ai_color:
            self.start_ai()

    def human_pass(self):
        if self.game_over or self.ai_thinking or self.board.to_move != self.human_color:
            return
        self.board.play(self.human_color, -1)
        self.redraw()
        self.update_info()
        self.status_var.set("你选择停一手")
        if self.board.finished:
            self.finish_game()
        else:
            self.start_ai()

    def undo(self):
        if self.ai_thinking or not self.board.history:
            return
        self.board.undo()
        if self.board.history and self.board.to_move != self.human_color:
            self.board.undo()
        self.game_over = False
        self.dead = set()
        self.generation += 1
        self.redraw()
        self.update_info()
        self.status_var.set("已悔棋，轮到你走")
        if self.board.to_move == self.ai_color:
            self.root.after(300, self.start_ai)

    def resign(self):
        if self.game_over:
            return
        if not messagebox.askyesno("认输", "确定认输吗？"):
            return
        self.game_over = True
        self.ai_thinking = False
        self.generation += 1
        self.dead = set()
        self.redraw()
        self.update_info()
        self.status_var.set("你已认输，AI 获胜")
        messagebox.showinfo("对局结束", "你已认输，本局 AI 获胜。")

    def count(self):
        text, b, w = self.board.result(self.dead)
        msg = "形势判断（数子法）\n黑 %.1f 目　白 %.1f 目（含贴目 %.1f）\n%s" % (b, w, self.board.komi, text)
        self.status_var.set(msg.replace("\n", "　"))
        messagebox.showinfo("形势判断", msg)

    def finish_game(self, reason="双方各连续过手三次"):
        self.game_over = True
        self.generation += 1                 # 让还在跑的 AI 线程作废
        self.ai_thinking = False
        dead = self.board.dead_groups()
        self.dead = dead
        g = self.board.grid
        db = sum(1 for p in dead if g[p] == BLACK)
        dw = sum(1 for p in dead if g[p] == WHITE)
        text, b, w = self.board.result(dead)
        self.status_var.set("终局（%s）：%s" % (reason, text))
        self.redraw()
        self.update_info()
        messagebox.showinfo(
            "终局",
            "终局原因：%s\n\n"
            "双方确认后，系统自动标注死子（棋盘上打红叉）：\n"
            "黑死 %d 子，白死 %d 子\n\n"
            "黑 %.1f 目\n白 %.1f 目（含贴目 %.1f）\n\n%s"
            % (reason, db, dw, b, w, self.board.komi, text))

    # ==================================================================
    # AI
    # ==================================================================
    def start_ai(self):
        if self.game_over or self.ai_thinking:
            return
        self.ai_thinking = True
        self.hover = -1
        self.redraw()
        self.status_var.set("AI 思考中…")
        color = self.board.to_move
        engine = self.engine_var.get()
        limit = self.time_var.get()
        # AI 线程必须拿到带历史着法的快照；KataGo 会按历史重放棋局。
        snapshot = self.board.copy(keep_history=True)
        gen = self.generation
        threading.Thread(target=self._ai_job,
                         args=(snapshot, color, engine, limit, gen),
                         daemon=True).start()
        self.root.after(60, self._poll_ai)

    def _ai_job(self, board, color, engine, limit, gen):
        visits = self._katago_visits(limit)
        if not engine.startswith("KataGo"):
            visits = None
        try:
            # 开局先查国赛棋谱开局库，命中就直接照谱走，省时间也省得开局乱下
            if engine.startswith("KataGo"):
                with self.katago_lock:
                    if self.katago is None:
                        self.katago = KataGoEngine(
                            visits=visits)
                    elif self.katago.visits != visits:
                        # 访问数是启动参数，改了要重建进程；
                        # 直接改字段不会影响已经在跑的 KataGo。
                        self.katago.stop()
                        self.katago = KataGoEngine(visits=visits)
                    res = self.katago.genmove(board, color)
                if res.get("resign"):
                    res["engine"] = engine
                    self.result_queue.put((gen, res))
                    return
                res["engine"] = engine
                # KataGo 自带完整规则与分析，不再套本地启发式裁判层。
                # 只保留规则复核，避免旧版“强制提子/强制停手”破坏神经网络判断。
                move = res.get("move", -1)
                if move >= 0 and (not board.is_legal(color, move) or
                                  board.is_repetition(color, move)):
                    alt = next((item[0] for item in res.get("rank", [])
                                if item[0] >= 0 and board.is_legal(color, item[0])
                                and not board.is_repetition(color, item[0])), -1)
                    if alt >= 0:
                        res["move"] = alt
                        res["tactic"] = "KataGo 着法未通过本地复核，改用候选着法"
                    else:
                        res = {
                            "move": -1,
                            "error": ("KataGo 返回了当前盘面非法着法 %s，"
                                      "且候选表里没有合法替代" %
                                      res.get("move_gtp", res.get("move"))),
                            "rank": [],
                            "elapsed": res.get("elapsed", 0),
                            "engine": engine,
                        }
                self.result_queue.put((gen, res))
                return
            o_move, o_note = opening.choose(board, color)
            if o_move >= 0:
                self.result_queue.put((gen, {"move": o_move, "rank": [],
                                             "elapsed": 0.0, "engine": engine,
                                             "tactic": o_note}))
                return
            if engine.startswith("MCTS"):
                eng = MCTS(color=color, time_limit=5.0, komi=board.komi)
            else:
                eng = AlphaBeta(color=color, depth=8, width=12,
                                time_limit=5.0, komi=board.komi)
            res = eng.search(board)
            # 决策裁判层：超级劫过滤 + 局部战术 + 停手/脱先/收官排序
            final, note = referee.choose(board, color, res.get("move", -1),
                                         res.get("rank", []), board.last_move)
            if final != res.get("move", -1):
                res["move"] = final
                res["tactic"] = note
            res["engine"] = engine
        except Exception as exc:                 # 保证界面不会因异常卡死
            res = {"move": -1, "error": repr(exc), "rank": [], "elapsed": 0,
                   "engine": engine}
        self.result_queue.put((gen, res))

    @staticmethod
    def _katago_visits(setting):
        """界面档位 -> KataGo 访问次数。"""
        digits = "".join(ch for ch in str(setting) if ch.isdigit())
        return int(digits) if digits else 3000

    def _poll_ai(self):
        try:
            alive = self.root.winfo_exists()
        except Exception:                        # 窗口已销毁（例如测试脚本收尾）
            return
        if not alive:
            return
        try:
            gen, res = self.result_queue.get_nowait()
        except queue.Empty:
            if self.ai_thinking:
                self.root.after(60, self._poll_ai)
            return
        if gen != self.generation:
            if self.ai_thinking and not self.game_over:
                self.root.after(60, self._poll_ai)
            return
        if self.game_over:
            self.ai_thinking = False
            return
        self.ai_thinking = False
        if res.get("error"):
            self.status_var.set("AI 出错：%s" % res["error"])
            return
        if res.get("resign"):
            self.game_over = True
            self.generation += 1
            self.ai_thinking = False
            self.status_var.set("KataGo 认输，你赢了")
            self.redraw()
            self.update_info()
            messagebox.showinfo("对局结束", "KataGo 判断败局已定，认输。")
            return
        move = res.get("move", -1)
        color = self.board.to_move
        note = res.get("tactic", "")
        if move == -1:
            self.board.play(color, -1)
            self.redraw()
            self.update_info()
            self.status_var.set("AI 停一手" + ("（%s）" % note if note else ""))
            if self.board.finished:
                self.finish_game()
            return
        ok, cap = self.board.play(color, move)
        if not ok:
            fail = "AI 返回了非法着法，已停止落子；请悔棋或新开一局"
            self.status_var.set(fail)
            self.set_analysis(fail)
            self.redraw()
            self.update_info()
            # 主动恢复一套新的 AI 进程：如果原因是常驻引擎状态损坏，
            # 下一手不应继续复用同一个坏进程。
            with self.katago_lock:
                if self.katago is not None:
                    self.katago.stop()
                    self.katago = None
            return
        self.show_analysis(res)
        if note:
            self.status_var.set("%s　%s" % (note, self.status_var.get()))
        self.redraw()
        self.update_info()
        elapsed = res.get("elapsed", 0)
        if res.get("engine", "").startswith("KataGo"):
            detail = "访问 %d 次｜当前方胜率 %.1f%%｜目差 %+.1f" % (
                res.get("visits", 0), res.get("winrate", 0) * 100,
                res.get("score_lead", 0))
        elif res.get("engine", "").startswith("MCTS"):
            detail = "模拟 %d 局" % res.get("simulations", 0)
        else:
            detail = "搜索 %d 个结点，深度 %d" % (
                res.get("nodes", 0), res.get("depth", 0))
        self.status_var.set("AI 落子 %s｜用时 %.1fs｜%s"
                            % (self.pos_name(move), elapsed, detail))
        if self.board.finished:
            self.finish_game()

    def show_analysis(self, res):
        lines = []
        rank = res.get("rank", [])
        engine = res.get("engine", "")
        for item in rank[:5]:
            mv, visits, wr = item[:3]
            name = "停一手" if mv == -1 else self.pos_name(mv)
            if engine.startswith("KataGo"):
                lead = item[3] if len(item) > 3 else 0.0
                lines.append("%-4s %5.1f%%  %+5.1f  %d" %
                             (name, wr * 100, lead, visits))
            elif engine.startswith("MCTS"):
                lines.append("%-4s   胜率 %5.1f%%   模拟 %d 局" % (name, wr * 100, visits))
            else:
                lines.append("%-4s   评估胜率 %5.1f%%" % (name, wr * 100))
        if not lines:
            lines.append("（暂无）")
        self.set_analysis("\n".join(lines))

    def set_analysis(self, text):
        self.analysis.config(state="normal")
        self.analysis.delete("1.0", "end")
        self.analysis.insert("1.0", text)
        self.analysis.config(state="disabled")

    # ==================================================================
    # 绘制
    # ==================================================================
    def redraw(self):
        c = self.canvas
        c.delete("all")
        size = self.board_size
        m = self.MARGIN
        cell = self.cell
        end = m + (size - 1) * cell

        c.create_rectangle(0, 0, self.CANVAS, self.CANVAS, fill="#17181c", outline="")
        c.create_rectangle(m - 18, m - 18, end + 18, end + 18,
                           fill=WOOD, outline="#8a5f22", width=2)
        for i in range(7):
            y = m - 14 + i * (end - m + 28) / 6.0
            c.create_line(m - 14, y, end + 14, y, fill="#d8ad5e")

        for i in range(size):
            p = m + i * cell
            c.create_line(m, p, end, p, fill="#6d4a1f")
            c.create_line(p, m, p, end, fill="#6d4a1f")
        c.create_rectangle(m, m, end, end, outline="#5c3d18", width=2)

        for (sx, sy) in STARS.get(size, []):
            px = m + (sx - 1) * cell
            py = m + (sy - 1) * cell
            c.create_oval(px - 3, py - 3, px + 3, py + 3, fill="#4a3212", outline="")

        fs = max(8, int(cell * 0.26))
        for i in range(size):
            p = m + i * cell
            c.create_text(p, m - 30, text=COLS[i], fill="#c9a86a", font=("Arial", fs))
            c.create_text(p, end + 30, text=COLS[i], fill="#c9a86a", font=("Arial", fs))
            c.create_text(m - 30, p, text=str(i + 1), fill="#c9a86a", font=("Arial", fs))
            c.create_text(end + 30, p, text=str(i + 1), fill="#c9a86a", font=("Arial", fs))

        g = self.board.grid
        r = cell * 0.46
        for p in self.board.points:
            v = g[p]
            if v == EMPTY:
                continue
            x, y = self.board.xy(p)
            self._draw_stone(m + (x - 1) * cell, m + (y - 1) * cell, r, v)
            if p in self.dead:
                cx, cy = m + (x - 1) * cell, m + (y - 1) * cell
                d = r * 0.62
                c.create_line(cx - d, cy - d, cx + d, cy + d, fill="#e2453c", width=3)
                c.create_line(cx - d, cy + d, cx + d, cy - d, fill="#e2453c", width=3)

        if self.board.last_move >= 0 and g[self.board.last_move] != EMPTY:
            x, y = self.board.xy(self.board.last_move)
            cx, cy = m + (x - 1) * cell, m + (y - 1) * cell
            rr = max(2.5, r * 0.24)
            c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                          fill="#e2544d", outline="")

        if self.show_num_var.get():
            numbers = {}
            for i, rec in enumerate(self.board.history, 1):
                if rec["pos"] >= 0:
                    numbers[rec["pos"]] = i
            fn = ("Arial", max(6, int(cell * 0.34)))
            for p, n in numbers.items():
                x, y = self.board.xy(p)
                cx, cy = m + (x - 1) * cell, m + (y - 1) * cell
                fill = "#f2f2f2" if g[p] == BLACK else "#1b1b1b"
                c.create_text(cx, cy, text=str(n), fill=fill, font=fn)

        if self.show_legal_var.get() and not self.game_over:
            for p in self.board.points:
                if (g[p] == EMPTY and self.board.is_legal(self.board.to_move, p)
                        and not self.board.is_repetition(self.board.to_move, p)):
                    x, y = self.board.xy(p)
                    cx, cy = m + (x - 1) * cell, m + (y - 1) * cell
                    c.create_oval(cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5,
                                  fill="#2f6f4f", outline="")

        if (self.hover >= 0 and not self.game_over and not self.ai_thinking
                and self.board.to_move == self.human_color
                and self.board.is_legal(self.human_color, self.hover)
                and not self.board.is_repetition(self.human_color, self.hover)):
            x, y = self.board.xy(self.hover)
            cx, cy = m + (x - 1) * cell, m + (y - 1) * cell
            fill = "#1b1b1b" if self.human_color == BLACK else "#f7f6f1"
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fill,
                          outline="#8a5f22", stipple="gray50")

    def _draw_stone(self, cx, cy, r, color):
        c = self.canvas
        c.create_oval(cx - r + 2, cy - r + 2.5, cx + r + 2, cy + r + 2.5,
                      fill="#b98f45", outline="")
        if color == BLACK:
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#1b1b1d", outline="#000000")
            c.create_oval(cx - r * 0.52, cy - r * 0.58, cx - r * 0.06, cy - r * 0.12,
                          fill="#5b5e64", outline="")
        else:
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#f7f6f1", outline="#b5b2a7")
            c.create_oval(cx - r * 0.5, cy - r * 0.56, cx - r * 0.08, cy - r * 0.14,
                          fill="#ffffff", outline="")

    # ==================================================================
    # 交互辅助
    # ==================================================================
    def event_to_pos(self, x, y):
        size = self.board_size
        m = self.MARGIN
        cell = self.cell
        gx = int(round((x - m) / cell)) + 1
        gy = int(round((y - m) / cell)) + 1
        if not (1 <= gx <= size and 1 <= gy <= size):
            return -1
        cx = m + (gx - 1) * cell
        cy = m + (gy - 1) * cell
        if abs(x - cx) > cell * 0.48 or abs(y - cy) > cell * 0.48:
            return -1
        return self.board.idx(gx, gy)

    def pos_name(self, pos):
        x, y = self.board.xy(pos)
        return "%s%d" % (COLS[x - 1], y)

    def on_motion(self, event):
        pos = self.event_to_pos(event.x, event.y)
        if pos != self.hover:
            self.hover = pos
            self.redraw()

    def on_leave(self, _event):
        if self.hover != -1:
            self.hover = -1
            self.redraw()

    def update_info(self):
        b = self.board
        turn = "黑棋" if b.to_move == BLACK else "白棋"
        who = "你" if b.to_move == self.human_color else "AI"
        engine = self.engine_var.get()
        if not engine.startswith("KataGo"):
            engine = "%s · %s" % (engine, ENGINE_VERSION)
        self.info_var.set(
            "手数 %d　　贴目 %.1f　　\n提子：黑 %d　白 %d\n轮到：%s（%s）\n引擎：%s"
            % (b.move_count, b.komi, b.captures[BLACK], b.captures[WHITE], turn, who,
               engine))

    # ==================================================================
    # 文件
    # ==================================================================
    def save_sgf(self):
        if not self.board.history:
            messagebox.showinfo("提示", "当前还没有落子。")
            return
        path = filedialog.asksaveasfilename(
            title="保存棋谱", defaultextension=".sgf",
            filetypes=[("SGF 棋谱", "*.sgf")], initialfile="对局.sgf")
        if not path:
            return
        text = sgf.to_sgf(self.board, "AI", "Human",
                          self.board.result(self.dead)[0] if self.game_over else "")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        self.status_var.set("棋谱已保存：%s" % os.path.basename(path))

    def load_sgf(self):
        path = filedialog.askopenfilename(title="载入棋谱",
                                          filetypes=[("SGF 棋谱", "*.sgf")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
            size, komi, _initial_black, _initial_white, moves = sgf.parse_sgf(text)
            board = Board(size, komi)
            for i, (color, x, y) in enumerate(moves, 1):
                if x is None:
                    ok, _ = board.play(color, -1)
                else:
                    ok, _ = board.play(color, board.idx(x, y))
                if not ok:
                    raise sgf.SGFError(
                        "第 %d 手 %s 无法重放（非法或造成同形重复）" %
                        (i, "黑" if color == BLACK else "白"))
        except Exception as exc:
            messagebox.showerror("载入失败", str(exc))
            return
        self.generation += 1
        self.ai_thinking = False
        self.size_var.set("%d 路" % size)
        self.board_size = size
        self.board = board
        self.cell = (self.CANVAS - 2 * self.MARGIN) / (size - 1)
        self.game_over = False
        self.dead = set()
        self.redraw()
        self.update_info()
        if board.finished:
            self.game_over = True
            self.dead = board.dead_groups()
            self.redraw()
            self.update_info()
            self.status_var.set("已载入终局棋谱：%s（%d 手）" %
                                (os.path.basename(path), len(moves)))
        else:
            self.status_var.set("已载入棋谱：%s（%d 手）" %
                                (os.path.basename(path), len(moves)))
            if board.to_move == self.ai_color:
                self.root.after(300, self.start_ai)

    def restart_katago(self):
        """换模型或引擎升级后，不必重启整个界面。"""
        if self.ai_thinking:
            self.status_var.set("AI 正在思考，请等这一手完成后再重置引擎")
            return
        with self.katago_lock:
            if self.katago is not None:
                self.katago.stop()
                self.katago = None
        self.status_var.set("KataGo 已重置，下一手会重新加载模型")

    def close(self):
        # 不用等 AI 线程放锁：先让界面退出，再强制结束引擎子进程。
        self.generation += 1
        engine = self.katago
        self.katago = None
        if engine is not None:
            engine.abort()
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def save_image(self):
        if render is None:
            messagebox.showwarning("缺少依赖", "导出图片需要 Pillow：pip install pillow")
            return
        path = filedialog.asksaveasfilename(
            title="导出棋盘图片", defaultextension=".png",
            filetypes=[("PNG 图片", "*.png")], initialfile="棋盘.png")
        if not path:
            return
        render.render_board(self.board, path, cell=52, show_numbers=self.show_num_var.get())
        self.status_var.set("图片已保存：%s" % os.path.basename(path))
