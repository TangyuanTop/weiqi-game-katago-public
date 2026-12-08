# -*- coding: utf-8 -*-
"""新规则与新决策层的测试。

覆盖：超级劫、大眼死活表、单眼死棋判死、停手判定、脱先、收官排序。
运行：python -X utf8 tests\test_rules_v3.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY
import referee

_ok = True


def check(name, cond, info=""):
    global _ok
    print("[%s] %s %s" % ("PASS" if cond else "FAIL", name, info))
    if not cond:
        _ok = False


# ----------------------------------------------------------------------
# 一、超级劫（整盘同形禁着）
# ----------------------------------------------------------------------
b = Board(5)
p = b.idx(3, 3)
h = b.hash ^ b.zob[p][BLACK]
b.pos_history.add(h)
check("超级劫：整盘同形重复被识别", b.is_repetition(BLACK, p) is True)
ok_play, _ = b.play(BLACK, p)
check("超级劫：play 直接拒绝重复着法", ok_play is False and b.grid[p] == EMPTY)
b.pos_history.discard(h)
check("超级劫：正常着法不误判", b.is_repetition(BLACK, p) is False)
b.play(BLACK, p)
b.undo()
check("超级劫：悔棋后局面哈希同步撤回", b.is_repetition(BLACK, p) is False)


# ----------------------------------------------------------------------
# 二、大眼气数表
# ----------------------------------------------------------------------
def pts(*coords):
    return {b.idx(x, y) for x, y in coords}


check("大眼：直三为死", b._big_eye_alive(pts((3, 3), (4, 3), (5, 3))) is False)
check("大眼：直四为活", b._big_eye_alive(pts((3, 3), (4, 3), (5, 3), (6, 3))) is True)
check("大眼：方四为死",
      b._big_eye_alive(pts((3, 3), (4, 3), (3, 4), (4, 4))) is False)
check("大眼：丁四为死",
      b._big_eye_alive(pts((3, 3), (4, 3), (5, 3), (4, 4))) is False)
check("大眼：直五为活",
      b._big_eye_alive(pts((2, 3), (3, 3), (4, 3), (5, 3), (6, 3))) is True)
check("大眼：刀把五为死",
      b._big_eye_alive(pts((3, 3), (4, 3), (3, 4), (4, 4), (5, 4))) is False)


# ----------------------------------------------------------------------
# 三、单眼直三整块棋判死（全盘唯一空点就是这只眼）
# ----------------------------------------------------------------------
def single_eye_board(size, xs, y):
    """造一块白棋围住一条横着的眼，外面填黑（左上角留一个气袋，黑棋才不会没气）。"""
    bd = Board(size)
    inner = {bd.idx(x, y) for x in xs}
    for x in (min(xs) - 1, max(xs) + 1):
        for yy in (y - 1, y, y + 1):
            bd.grid[bd.idx(x, yy)] = WHITE
    for x in xs:
        bd.grid[bd.idx(x, y - 1)] = WHITE
        bd.grid[bd.idx(x, y + 1)] = WHITE
    pocket = {bd.idx(1, 1), bd.idx(1, 2), bd.idx(2, 1)}
    for q in bd.points:
        if bd.grid[q] == EMPTY and q not in inner and q not in pocket:
            bd.grid[q] = BLACK
    return bd


d3 = single_eye_board(7, (3, 4, 5), 4)
dead3 = d3.dead_groups()
check("直三单眼白棋判死", len(dead3) == 12, "死子 %d" % len(dead3))

d4 = single_eye_board(7, (2, 3, 4, 5), 4)
check("直四单眼白棋不判死", len(d4.dead_groups()) == 0,
      "死子 %d" % len(d4.dead_groups()))

# 被完全包围、一眼都没有的白子，仍然判死
b2 = Board(7)
b2.grid[b2.idx(4, 4)] = WHITE
for q in b2.points:
    if b2.grid[q] == EMPTY and q != b2.idx(4, 4):
        b2.grid[q] = BLACK
check("无眼白子判死", b2.idx(4, 4) in b2.dead_groups())


# ----------------------------------------------------------------------
# 四、停手判定
# ----------------------------------------------------------------------
def split_board(size, fill_middle):
    bd = Board(size)
    half = size // 2
    for x in range(1, size + 1):
        for y in range(1, size + 1):
            q = bd.idx(x, y)
            if x <= half:
                bd.grid[q] = BLACK
            elif x > size - half:
                bd.grid[q] = WHITE
            elif fill_middle:
                bd.grid[q] = BLACK if y % 2 else WHITE
    bd.move_count = 4 * size
    return bd


b3 = split_board(7, False)
check("停手：还有中立大场时不停", referee.should_pass(b3, BLACK) is False)

b4 = split_board(7, True)
check("停手：只剩确定地时主动停手", referee.should_pass(b4, BLACK) is True)

b5 = Board(5)
b5.grid[b5.idx(2, 2)] = WHITE
b5.grid[b5.idx(1, 2)] = BLACK
b5.grid[b5.idx(3, 2)] = BLACK
b5.grid[b5.idx(2, 1)] = BLACK      # 白棋只剩 (2,3) 一口气
b5.move_count = 20
check("停手：有棋可吃时不停", referee.should_pass(b5, BLACK) is False)


# ----------------------------------------------------------------------
# 五、脱先：对方下小棋时不跟着走
# ----------------------------------------------------------------------
b6 = Board(19)
for x, y in ((4, 4), (4, 5), (5, 4)):
    b6.grid[b6.idx(x, y)] = BLACK          # AI（黑）已经有一个角
b6.grid[b6.idx(2, 2)] = WHITE              # 对手在二线落子（气够，不是打吃）
b6.to_move = BLACK
b6.move_count = 30
big = referee.best_big_point(b6, BLACK)
final, note = referee.choose(b6, BLACK, b6.idx(3, 3), [], b6.idx(2, 2))
check("脱先：对方下小棋时不贴着他走", final == big and final != b6.idx(3, 3),
      "改走 %s｜%s" % (b6.xy(final), note))


# ----------------------------------------------------------------------
# 六、收官排序：优先吃子
# ----------------------------------------------------------------------
b7 = Board(7)
for x, y in ((3, 4), (5, 4), (4, 3)):
    b7.grid[b7.idx(x, y)] = BLACK          # 白单子剩 (4,5) 一口气
b7.grid[b7.idx(4, 4)] = WHITE
for x in range(1, 8):
    for y in range(1, 8):
        q = b7.idx(x, y)
        if b7.grid[q] == EMPTY and (x, y) not in ((4, 5),):
            pass                              # 其余留空，模拟收官阶段
ep, ev = referee.endgame_move(b7, BLACK)
check("收官：按目数挑最大的一手（吃子）", ep == b7.idx(4, 5),
      "选中 %s 价值 %.1f" % (b7.xy(ep) if ep >= 0 else "无", ev))

big_board = Board(19)
check("收官：开局阶段不介入", referee.endgame_move(big_board, BLACK)[0] == -1)


print()
print("ALL PASS" if _ok else "有 FAIL，见上")
sys.exit(0 if _ok else 1)