# -*- coding: utf-8 -*-
"""规则、搜索和 SGF 的状态边界回归测试。"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE
from ai_mcts import MCTS
from ai_alphabeta import AlphaBeta
import sgf


def sgf_board(text):
    size, komi, _ab, _aw, moves = sgf.parse_sgf(text)
    board = Board(size, komi)
    for color, x, y in moves:
        pos = -1 if x is None else board.idx(x, y)
        ok, _ = board.play(color, pos)
        assert ok, "SGF 重放失败：%s" % ((color, x, y),)
    return board


def test_sgf_roundtrip_and_legacy_pass():
    board = Board(19)
    for color, xy in ((BLACK, (4, 4)), (WHITE, (16, 16)),
                      (BLACK, (16, 4)), (WHITE, (4, 16))):
        assert board.play(color, board.idx(*xy))[0]

    text = sgf.to_sgf(board, result="黑胜 0.5 目")
    size, komi, _ab, _aw, moves = sgf.parse_sgf(text)
    assert size == 19 and komi == 7.5
    assert moves == [(BLACK, 4, 4), (WHITE, 16, 16),
                     (BLACK, 16, 4), (WHITE, 4, 16)]

    legacy = sgf_board("(;GM[1]FF[4]SZ[19];B[tt];W[dd])")
    assert [rec["pos"] for rec in legacy.history] == [-1, legacy.idx(4, 4)]


def test_sgf_rejects_unsafe_input():
    bad = [
        "(;SZ[19];B[pd](;W[dd])(;W[qp]))",      # 分支
        "(;SZ[9];B[kk])",                         # 越界
        "(;SZ[19];W[dd])",                        # 应黑先走
        "(;SZ[19]AB[dd][pp];W[dp])",             # 初始摆子 / 让子
        "(;SZ[19];B[dd];W[pp]C[未闭合)",          # 属性值未闭合
    ]
    for text in bad:
        try:
            sgf.parse_sgf(text)
        except sgf.SGFError:
            pass
        else:
            raise AssertionError("危险 SGF 应被拒绝：%s" % text)


def test_mcts_does_not_play_after_finished():
    board = Board(9)
    for _ in range(3):
        board.play(BLACK, -1)
        board.play(WHITE, -1)
    assert board.finished
    before = (bytes(board.grid), board.move_count, board.passes)
    engine = MCTS(BLACK, time_limit=0.05, seed=1)
    value, seq = engine._playout(board.copy())
    assert 0.0 <= value <= 1.0
    assert seq == []
    assert (bytes(board.grid), board.move_count, board.passes) == before


def test_mcts_playout_does_not_mutate_source():
    board = Board(5)
    board.play(BLACK, board.idx(1, 2))
    board.play(WHITE, board.idx(1, 3))
    board.grid[board.idx(1, 2)] = BLACK
    board.to_move = BLACK
    board.last_move = board.idx(1, 2)
    before = (bytes(board.grid), dict(board.captures))
    engine = MCTS(BLACK, time_limit=0.05, seed=2)
    value, seq = engine._playout(board.copy())
    assert 0.0 <= value <= 1.0 and seq
    assert (bytes(board.grid), dict(board.captures)) == before


def test_superko_candidates_are_legal():
    board = Board(5)
    board.play(BLACK, board.idx(3, 3))
    board.play(WHITE, board.idx(1, 5))
    p = board.idx(4, 4)
    h = board.hash ^ board.zob[p][BLACK]
    board.pos_history.add(h)
    assert board.is_repetition(BLACK, p)
    candidates = MCTS(BLACK, time_limit=0.05, seed=3)._candidates(
        board, strict=True)
    assert p not in candidates
    moves = AlphaBeta(BLACK, depth=2, width=8)._gen_moves(board, 8)
    assert p not in moves


def test_large_board_coordinates():
    import katago_engine
    board = Board(25)
    assert katago_engine.pos_to_gtp(board.idx(25, 25), board) == "Z25"
    assert katago_engine.gtp_to_pos("Z25", 25) == board.idx(25, 25)


def main():
    test_sgf_roundtrip_and_legacy_pass()
    test_sgf_rejects_unsafe_input()
    test_mcts_does_not_play_after_finished()
    test_mcts_playout_does_not_mutate_source()
    test_superko_candidates_are_legal()
    test_large_board_coordinates()
    print("ALL EDGE CASE TESTS PASS")


if __name__ == "__main__":
    main()
