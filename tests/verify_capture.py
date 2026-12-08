# -*- coding: utf-8 -*-
"""tests/verify_capture.py —— 用独立实现逐手校验提子是否正确

用法：python tests/verify_capture.py demo_game.sgf
对每一手：
    1. 用朴素 BFS 找出"落子后必然无气"的对方棋块（落子前只剩这最后一气）；
    2. 落子后这些棋块必须全部消失；
    3. 其它棋块必须仍在盘上且有气；
    4. 引擎报告的提子数必须与朴素计算一致。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY
import sgf


def naive_group(board, pos):
    g = board.grid
    color = g[pos]
    seen = {pos}
    libs = set()
    stack = [pos]
    while stack:
        p = stack.pop()
        x, y = board.xy(p)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (1 <= nx <= board.size and 1 <= ny <= board.size):
                continue
            q = board.idx(nx, ny)
            if g[q] == EMPTY:
                libs.add(q)
            elif g[q] == color and q not in seen:
                seen.add(q)
                stack.append(q)
    return seen, libs


def verify(path):
    with open(path, encoding="utf-8") as f:
        size, komi, _initial_black, _initial_white, moves = sgf.parse_sgf(f.read())
    board = Board(size, komi)
    problems = 0

    for no, (color, x, y) in enumerate(moves, 1):
        if x is None:
            board.play(color, -1)
            continue
        pos = board.idx(x, y)
        opp = WHITE if color == BLACK else BLACK

        # 落子前，记录对方各棋块的气
        groups = {}
        for p in board.points:
            if board.grid[p] == opp:
                stones, libs = naive_group(board, p)
                groups[frozenset(stones)] = libs

        doomed = [s for s, libs in groups.items() if libs == {pos}]
        expect_capture = sum(len(s) for s in doomed)

        ok, cap = board.play(color, pos)
        if not ok:
            print("第 %d 手非法：%s%d" % (no, "黑" if color == BLACK else "白", y))
            problems += 1
            continue

        if cap != expect_capture:
            print("第 %d 手提子数不符：引擎 %d，独立计算 %d" % (no, cap, expect_capture))
            problems += 1

        for s in doomed:
            left = [q for q in s if board.grid[q] != EMPTY]
            if left:
                print("第 %d 手应提未提：%d 子残留" % (no, len(left)))
                problems += 1

        # 其余棋块必须仍有气
        seen = set()
        for p in board.points:
            if board.grid[p] != EMPTY and p not in seen:
                stones, libs = naive_group(board, p)
                seen |= stones
                if not libs:
                    print("第 %d 手后出现无气棋块（%d 子）" % (no, len(stones)))
                    problems += 1

    print("%s：共 %d 手，问题 %d 处" % (os.path.basename(path), len(moves), problems))
    return problems


if __name__ == "__main__":
    targets = sys.argv[1:] or ["demo_game.sgf"]
    total = sum(verify(t) for t in targets)
    sys.exit(0 if total == 0 else 1)
