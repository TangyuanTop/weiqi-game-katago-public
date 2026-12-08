# -*- coding: utf-8 -*-
"""随机对局逐手差分测试：独立重算气、提子和哈希。"""

import random
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY


def neighbors_of(board, p):
    x, y = board.xy(p)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + dx, y + dy
        if 1 <= nx <= board.size and 1 <= ny <= board.size:
            yield board.idx(nx, ny)


def group_of(grid, board, start):
    color = grid[start]
    seen = {start}
    libs = set()
    stack = [start]
    while stack:
        p = stack.pop()
        for q in neighbors_of(board, p):
            if grid[q] == EMPTY:
                libs.add(q)
            elif grid[q] == color and q not in seen:
                seen.add(q)
                stack.append(q)
    return seen, libs


def all_dead_groups(grid, board, color):
    dead = set()
    seen = set()
    for p in board.points:
        if grid[p] == color and p not in seen:
            stones, libs = group_of(grid, board, p)
            seen |= stones
            if not libs:
                dead |= stones
    return dead


def test_game(seed, size=9, moves=140):
    rng = random.Random(seed)
    board = Board(size)
    for step in range(moves):
        color = board.to_move
        before_grid = bytearray(board.grid)
        before_hash = board.hash
        before_caps = dict(board.captures)
        legal = [p for p in board.legal_moves(color)
                 if not board.is_repetition(color, p)]
        if not legal or rng.random() < 0.025:
            pos = -1
        else:
            pos = rng.choice(legal)

        if pos == -1:
            ok, cap = board.play(color, -1)
            assert ok and cap == 0
            continue

        # 独立计算落子后的盘面与提子，不调用 Board 的 group/is_legal。
        expected = bytearray(before_grid)
        expected[pos] = color
        opp = WHITE if color == BLACK else BLACK
        captured = all_dead_groups(expected, board, opp)
        for p in captured:
            expected[p] = EMPTY

        ok, cap = board.play(color, pos)
        assert ok, "seed=%d step=%d 合法点被拒绝" % (seed, step + 1)
        assert board.grid == expected, "seed=%d step=%d 盘面不一致" % (seed, step + 1)
        assert cap == len(captured), (
            "seed=%d step=%d 提子数 %d != %d" %
            (seed, step + 1, cap, len(captured)))
        assert board.captures[color] == before_caps[color] + len(captured)

        expected_hash = before_hash ^ board.zob[pos][color]
        for p in captured:
            expected_hash ^= board.zob[p][opp]
        assert board.hash == expected_hash, "seed=%d step=%d 哈希不一致" % (seed, step + 1)

        # 每一块都至少有一口气。
        seen = set()
        for p in board.points:
            if board.grid[p] != EMPTY and p not in seen:
                stones, libs = group_of(board.grid, board, p)
                seen |= stones
                assert libs, "seed=%d step=%d 出现无气棋块" % (seed, step + 1)


def main():
    games = 40
    for seed in range(games):
        test_game(seed, size=9, moves=150)
    print("ALL RANDOM DIFFERENTIAL TESTS PASS (%d games)" % games)


if __name__ == "__main__":
    main()
