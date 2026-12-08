# -*- coding: utf-8 -*-
"""复现“AI 没应手 / 停一手”的同步回归检查。

用法：
    python tests/check_katago_sync.py
    python tests/check_katago_sync.py --sgf 对局.sgf --visits 800
"""

import argparse
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY
from katago_engine import KataGoEngine, gtp_to_pos, pos_to_gtp
import sgf


class TraceEngine(KataGoEngine):
    """记录 GTP 命令，用于核对重放是否完整。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.commands = []

    def _command(self, command, timeout=None):
        self.commands.append(command)
        return super()._command(command, timeout=timeout)


def load_moves(board, path):
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        size, komi, _initial_black, _initial_white, moves = sgf.parse_sgf(f.read())
    if size != board.size:
        raise SystemExit("SGF 是 %d 路，当前检查器只跑 19 路" % size)
    for color, x, y in moves:
        pos = -1 if x is None else board.idx(x, y)
        ok, _ = board.play(color, pos)
        if not ok:
            raise SystemExit("SGF 第 %d 手无法重放：%s %s" %
                             (board.move_count + 1, color, (x, y)))


def build_deterministic_game(board, moves=57):
    """用固定种子生成 57 手合法对局，保证脚本可重复。"""
    rng = random.Random(20261208)
    while board.move_count < moves:
        legal = [p for p in board.legal_moves(board.to_move)
                 if not board.is_repetition(board.to_move, p)]
        if not legal:
            board.play(board.to_move, -1)
            continue
        board.play(board.to_move, rng.choice(legal))


def replay_trace(board, commands):
    """把引擎实际发送的 clear_board 后着法再走一遍。"""
    out = Board(board.size, board.komi)
    started = False
    for command in commands:
        if command.startswith("clear_board"):
            started = True
            continue
        if not started or not command.startswith("play "):
            continue
        _, color, coord = command.split(maxsplit=2)
        c = BLACK if color == "B" else WHITE
        pos = gtp_to_pos(coord, board.size)
        ok, _ = out.play(c, pos)
        if not ok:
            raise AssertionError("重放失败：%s" % command)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sgf", default="")
    ap.add_argument("--moves", type=int, default=57)
    ap.add_argument("--visits", type=int, default=800)
    args = ap.parse_args()

    board = Board(19)
    if args.sgf:
        load_moves(board, args.sgf)
    else:
        build_deterministic_game(board, args.moves)

    # 1) copy() 的默认轻量副本仍为空历史；AI 快照必须完整。
    light = board.copy()
    snapshot = board.copy(keep_history=True)
    print("[1] 原盘历史=%d  轻量副本=%d  AI 快照=%d" %
          (len(board.history), len(light.history), len(snapshot.history)))
    assert len(light.history) == 0
    assert len(snapshot.history) == len(board.history), "AI 快照丢了棋谱"
    assert snapshot.grid == board.grid, "AI 快照盘面不一致"
    print("    PASS: AI 快照保留完整棋谱")

    # 2) 实际调用 KataGo，并记录它收到的 GTP 命令。
    engine = TraceEngine(visits=args.visits, timeout=90)
    if not engine.available:
        print("    SKIP: %s" % engine.environment_hint().replace("\n", " | "))
        return 2
    try:
        res = engine.genmove(snapshot, snapshot.to_move)
    finally:
        engine.stop()
    print("[2] KataGo 着法=%s 访问=%d 胜率=%.1f%% 目差=%+.2f 用时=%.2fs" %
          (res.get("move_gtp", "pass"), res.get("visits", 0),
           res.get("winrate", 0) * 100, res.get("score_lead", 0),
           res.get("elapsed", 0)))
    replay = replay_trace(snapshot, engine.commands)
    assert replay.grid == board.grid, "KataGo 收到的盘面与原盘不一致"
    print("    PASS: GTP 重放后的盘面与原盘一致")

    # 3) 引擎着法必须能落在当前盘面。
    move = res.get("move", -1)
    assert res.get("rank"), "KataGo 没有返回候选着法"
    if move >= 0:
        assert snapshot.grid[move] == EMPTY, "KataGo 选了已有棋子的点"
        assert snapshot.is_legal(snapshot.to_move, move), "KataGo 着法非法"
    print("    PASS: 着法与候选通过本地规则复核")
    for item in res.get("rank", [])[:5]:
        mv = item[0]
        name = "pass" if mv < 0 else pos_to_gtp(mv, board)
        print("      %-4s  访问 %d  胜率 %.1f%%  目差 %+.2f" %
              (name, item[1], item[2] * 100, item[3]))
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
