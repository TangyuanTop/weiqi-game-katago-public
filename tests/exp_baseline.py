# -*- coding: utf-8 -*-
"""exp_baseline.py —— 基线对照实验：MCTS / α-β 分别对"随机走子"的棋力

随机走子只会在合法点里随便挑一个，作为"会不会下棋"的下限参照。
同时统计两个引擎的搜索速度（模拟次数/秒、搜索结点/秒）。

    python tests/exp_baseline.py --limit 0.2 --games 2
"""

import argparse
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE          # noqa: E402
from ai_mcts import MCTS                        # noqa: E402
from ai_alphabeta import AlphaBeta              # noqa: E402


class RandomPlayer:
    """随机走子：只保证合法，不做任何搜索。"""

    def __init__(self, color, seed=None):
        self.color = color
        self.rng = random.Random(seed)

    def search(self, board):
        moves = [p for p in board.legal_moves(board.to_move)
                 if not board.is_repetition(board.to_move, p)]
        mv = self.rng.choice(moves) if moves else -1
        return {"move": mv, "winrate": 0.5, "visits": 0, "simulations": 0,
                "nodes": 0, "elapsed": 0.0, "rank": []}


def make(name, color, limit, seed):
    if name == "mcts":
        return MCTS(color=color, time_limit=limit, seed=seed)
    if name == "ab":
        return AlphaBeta(color=color, time_limit=limit)
    return RandomPlayer(color, seed)


def run(size, black_name, white_name, limit, seed, opening=4, max_moves=400):
    rng = random.Random(seed)
    board = Board(size)
    engines = {BLACK: make(black_name, BLACK, limit, seed),
               WHITE: make(white_name, WHITE, limit, seed + 1)}
    for _ in range(opening):
        ms = [p for p in board.legal_moves(board.to_move)
              if not board.is_repetition(board.to_move, p)]
        if not ms:
            break
        board.play(board.to_move, rng.choice(ms))
    used = []
    while board.passes < 2 and board.move_count < max_moves:
        c = board.to_move
        t0 = time.time()
        res = engines[c].search(board)
        used.append(time.time() - t0)
        mv = res["move"]
        if mv != -1 and not board.is_legal(c, mv):
            mv = -1
        board.play(c, mv)
    text, b, w = board.result()
    return "%s 对 %s：%s（共 %d 手，平均每手 %.2fs）" % (
        black_name, white_name, text, board.move_count, sum(used) / max(1, len(used)))


def speed(size=9, limit=1.0):
    """测量两个引擎的搜索速度。"""
    board = Board(size)
    for p in [(2, 2), (6, 2), (2, 6), (6, 6), (4, 4)]:
        board.play(board.to_move, board.idx(p[0], p[1]))
    m = MCTS(BLACK, time_limit=limit, seed=1)
    r = m.search(board)
    ab = AlphaBeta(BLACK, time_limit=limit)
    r2 = ab.search(board)
    print("MCTS：%.0f 次模拟/秒（%.1fs 内 %d 次，候选前五：%s）"
          % (r["simulations"] / r["elapsed"], r["elapsed"], r["simulations"],
             ", ".join("(%d,%d)" % board.xy(mv) for mv, _, _ in r["rank"][:3])))
    print("α-β：%.0f 个结点/秒（%.1fs 内 %d 个结点，深度 %d）"
          % (r2["nodes"] / r2["elapsed"], r2["elapsed"], r2["nodes"], r2["depth"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=9)
    ap.add_argument("--limit", type=float, default=0.2)
    ap.add_argument("--games", type=int, default=2)
    ap.add_argument("--speed", action="store_true", help="只测搜索速度")
    args = ap.parse_args()

    if args.speed:
        speed(args.size, max(args.limit, 1.0))
        return

    for i in range(args.games):
        if i % 2 == 0:
            print(run(args.size, "mcts", "random", args.limit, 200 + i))
            print(run(args.size, "ab", "random", args.limit, 300 + i))
        else:
            print(run(args.size, "random", "mcts", args.limit, 200 + i))
            print(run(args.size, "random", "ab", args.limit, 300 + i))


if __name__ == "__main__":
    main()
