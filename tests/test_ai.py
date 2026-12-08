# -*- coding: utf-8 -*-
"""tests/test_ai.py —— AI 引擎与整体流程测试"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY
from ai_mcts import MCTS
from ai_alphabeta import AlphaBeta
from selfplay import play_game


def test_engines_return_legal_move():
    rnd = random.Random(11)
    for name, engine in (("MCTS", MCTS(BLACK, time_limit=0.3)),
                         ("AlphaBeta", AlphaBeta(BLACK, depth=4, width=8, time_limit=0.3))):
        for game in range(3):
            b = Board(9)
            for _ in range(12):
                moves = b.legal_moves(b.to_move)
                if not moves:
                    break
                b.play(b.to_move, rnd.choice(moves))
            res = engine.search(b)
            assert "move" in res
            if res["move"] != -1:
                assert b.is_legal(b.to_move, res["move"]), (name, res["move"])
            print("[OK] %s 返回合法着法（第 %d 局）" % (name, game + 1))


def test_alphabeta_obvious_capture():
    """对方三子只剩一气时，α-β 应当提子。"""
    b = Board(9)
    seq = [(BLACK, 4, 2), (WHITE, 4, 3), (BLACK, 5, 2), (WHITE, 5, 3),
           (BLACK, 6, 2), (WHITE, 6, 3), (BLACK, 4, 4), (WHITE, 9, 9),
           (BLACK, 5, 4), (WHITE, 9, 7), (BLACK, 6, 4), (WHITE, 7, 9),
           (BLACK, 3, 3), (WHITE, 2, 9)]
    for c, x, y in seq:
        ok, _ = b.play(c, b.idx(x, y))
        assert ok, (c, x, y)
    # 白 (4,3)(5,3)(6,3) 连成一块，仅剩 (7,3) 一气
    whites, libs = b.group(b.idx(4, 3))
    assert len(whites) == 3 and libs == 1, (len(whites), libs)
    assert b.to_move == BLACK
    eng = AlphaBeta(BLACK, depth=4, width=10, time_limit=1.0)
    res = eng.search(b)
    assert res["move"] == b.idx(7, 3), "应提掉白三子，实际 %s" % (b.xy(res["move"]),)
    print("[OK] α-β 抓住提子机会")


def test_selfplay_consistency():
    r = play_game(size=9, black="mcts", white="ab", limit=0.03, verbose=False)
    b = r["board"]
    for p in b.points:
        if b.grid[p] != EMPTY:
            _, libs = b.group(p)
            assert libs > 0
    print("[OK] 自对弈 %d 手，结果 %s" % (r["moves"], r["text"]))


if __name__ == "__main__":
    test_engines_return_legal_move()
    test_alphabeta_obvious_capture()
    test_selfplay_consistency()
    print("AI 测试全部通过")
