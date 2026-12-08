# -*- coding: utf-8 -*-
"""tests/test_rules.py —— 规则引擎单元测试（直接运行：python tests/test_rules.py）"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from goboard import Board, BLACK, WHITE, EMPTY


def setup(board, black, white):
    for (x, y) in black:
        board.grid[board.idx(x, y)] = BLACK
    for (x, y) in white:
        board.grid[board.idx(x, y)] = WHITE


def test_capture():
    b = Board(9)
    b.play(WHITE, b.idx(1, 1))          # 白角上一子
    b.play(BLACK, b.idx(2, 1))
    ok, cap = b.play(BLACK, b.idx(1, 2))  # 提掉白子
    assert ok and cap == 1, (ok, cap)
    assert b.grid[b.idx(1, 1)] == EMPTY
    assert b.captures[BLACK] == 1
    print("[OK] 提子")


def test_suicide():
    b = Board(5)
    setup(b, [], [(1, 2), (2, 1)])
    assert not b.is_legal(BLACK, b.idx(1, 1)), "自杀点应非法"
    ok, _ = b.play(BLACK, b.idx(1, 1))
    assert not ok
    print("[OK] 禁着点（自杀）")


def test_ko():
    b = Board(5)
    black = [(2, 1), (1, 2), (2, 3)]
    white = [(3, 1), (2, 2), (3, 3), (4, 2)]
    setup(b, black, white)
    b.to_move = BLACK
    ok, cap = b.play(BLACK, b.idx(3, 2))     # 提单子
    assert ok and cap == 1
    assert b.ko == b.idx(2, 2), "应形成劫"
    assert not b.is_legal(WHITE, b.idx(2, 2)), "劫争应立即回提禁止"
    b.play(WHITE, b.idx(5, 5))               # 他处落子
    assert b.ko == -1                        # 劫争解除
    print("[OK] 劫争")


def test_undo():
    b = Board(9)
    b.play(BLACK, b.idx(3, 3))
    b.play(WHITE, b.idx(4, 4))
    b.undo()
    assert b.grid[b.idx(4, 4)] == EMPTY and b.to_move == WHITE
    b.undo()
    assert b.grid[b.idx(3, 3)] == EMPTY and b.to_move == BLACK and b.move_count == 0
    print("[OK] 悔棋")


def test_score():
    b = Board(5)
    setup(b, [(2, y) for y in range(1, 6)], [(4, y) for y in range(1, 6)])
    black, white = b.score()
    assert (black, white) == (10, 10), (black, white)
    print("[OK] 数子", black, white)


def test_random_games():
    rnd = random.Random(2026)
    for g in range(30):
        b = Board(9)
        for _ in range(400):
            color = b.to_move
            moves = b.legal_moves(color)
            if not moves or rnd.random() < 0.03:
                b.play(color, -1)
            else:
                b.play(color, rnd.choice(moves))
            if b.passes >= 2:
                break
        # 棋盘上每块棋都必须至少有一口气
        for p in b.points:
            if b.grid[p] != EMPTY:
                _, libs = b.group(p)
                assert libs > 0, "出现无气棋块"
        black, white = b.score()
        assert black + white <= 81
    print("[OK] 30 局随机对局，棋块气与数子一致")


if __name__ == "__main__":
    test_capture()
    test_suicide()
    test_ko()
    test_undo()
    test_score()
    test_random_games()
    print("全部规则测试通过")
