# -*- coding: utf-8 -*-
"""按《围棋简明规则》新增规则的测试：三次过手终局、悔棋恢复、死子判定、数子含死子、局部紧气。"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY
import aitactics

out = []
ok_all = True


def check(name, cond, extra=""):
    global ok_all
    ok_all = ok_all and bool(cond)
    out.append("%s %s %s" % ("[PASS]" if cond else "[FAIL]", name, extra))


# ---------------------------------------------------------------- 1 三次过手
b = Board(9)
b.play(BLACK, -1)
b.play(WHITE, -1)
b.play(BLACK, -1)
b.play(WHITE, -1)
b.play(BLACK, -1)
check("黑连续过手3次", b.pass_b == 3, "pass_b=%d" % b.pass_b)
check("白连续过手2次时尚未终局", (not b.finished), "finished=%s" % b.finished)
b.play(WHITE, -1)
check("双方各三次过手 → 终局", b.finished, "pass_b=%d pass_w=%d" % (b.pass_b, b.pass_w))

c = Board(9)
c.play(BLACK, -1)
c.play(WHITE, -1)
c.play(WHITE, 20)
check("落子后连续过手计数清零", c.pass_b == 0 and c.pass_w == 0,
      "pass_b=%d pass_w=%d" % (c.pass_b, c.pass_w))

d = Board(9)
d.play(BLACK, -1)
d.play(WHITE, -1)
d.play(BLACK, -1)
d.undo()
check("悔棋恢复过手计数", d.pass_b == 1 and d.pass_w == 1,
      "pass_b=%d pass_w=%d" % (d.pass_b, d.pass_w))

# ---------------------------------------------------------------- 2 死子判定
# 黑 4x4 空心环：内部 2x2 空区是一只眼；外围全被白棋包住 → 死
e = Board(9)
ring = [(3, 3), (4, 3), (5, 3), (6, 3),
        (3, 4), (6, 4),
        (3, 5), (6, 5),
        (3, 6), (4, 6), (5, 6), (6, 6)]
wall = []
for x in range(2, 8):
    wall += [(x, 2), (x, 7)]
for y in range(2, 8):
    wall += [(2, y), (7, y)]
for (x, y) in ring:
    e.grid[y * e.W + x] = BLACK
for (x, y) in wall:
    e.grid[y * e.W + x] = WHITE
st, _ = e.group(3 * e.W + 3)
check("黑环只有一只眼", e.eyes(st) == 1, "eyes=%d" % e.eyes(st))
alive_or_not = e.dead_groups()
check("只有一只眼的黑环被判死", all(p in alive_or_not for p in st),
      "死子=%d/%d" % (len([p for p in st if p in alive_or_not]), len(st)))
bb, ww = e.score(alive_or_not)
bb2, ww2 = e.score()
check("死子不计入黑方、其点归白方", bb <= 4 and ww - ww2 == bb2,
      "黑 %d→%d 白 %d→%d" % (bb2, bb, ww2, ww))

# 两只真眼的棋块 → 活
f = Board(9)
for (x, y) in [(x, y) for x in range(2, 7) for y in range(2, 7)]:
    f.grid[y * f.W + x] = BLACK
f.grid[3 * f.W + 3] = EMPTY          # 内部两眼
f.grid[5 * f.W + 5] = EMPTY
st2, _ = f.group(2 * f.W + 2)
check("黑块两只真眼", f.eyes(st2) >= 2, "eyes=%d" % f.eyes(st2))
check("两只眼的棋块不判死", not (set(st2) & f.dead_groups()))

# 旷野孤子不算死
g2 = Board(9)
g2.grid[4 * g2.W + 4] = BLACK
check("旷野孤子不判死", (4 * g2.W + 4) not in g2.dead_groups(),
      "死子=%d" % len(g2.dead_groups()))

# 棋盘边上的活棋（角上一只眼 + 边）不判死
h0 = Board(9)
for (x, y) in [(1, 1), (2, 1), (1, 2)]:
    h0.grid[y * h0.W + x] = BLACK
for (x, y) in [(3, 1), (3, 2), (2, 2), (1, 3), (2, 3), (3, 3)]:
    h0.grid[y * h0.W + x] = WHITE
check("角上被围的黑棋判死", len(h0.dead_groups()) >= 1, "死子=%d" % len(h0.dead_groups()))

# ---------------------------------------------------------------- 3 局部紧气
h = Board(9)
h.play(BLACK, 4 * h.W + 4)          # 人下 (4,4)，四气
h.play(WHITE, 2 * h.W + 2)          # 白随手远走
mv, info = aitactics.pressure_move(h, WHITE, 4 * h.W + 4)
check("能找到贴身紧气的点", mv >= 0, "move=%s info=%s" % (mv, info))
if mv >= 0:
    h2 = h.copy()
    ok, cap = h2.play(WHITE, mv)
    libs = len(h2._libs_of(h2.group(4 * h.W + 4)[0]))
    check("紧气后黑子气变少", ok and libs < 4, "气 %d→%d" % (4, libs))

final, note = aitactics.choose(h, WHITE, 2 * h.W + 2, 4 * h.W + 4)
check("引擎跑远时改走局部", final != 2 * h.W + 2, "final=%s note=%s" % (final, note))

# 打吃时一定提子
k2 = Board(9)
k2.grid[4 * k2.W + 4] = WHITE
k2.grid[3 * k2.W + 4] = BLACK
k2.grid[5 * k2.W + 4] = BLACK
k2.grid[4 * k2.W + 3] = BLACK
mv2, info2 = aitactics.pressure_move(k2, BLACK, 4 * k2.W + 4)
check("白单子只剩一气时能提掉", info2.get("captured") == 1,
      "move=%s info=%s" % (mv2, info2))

# ---------------------------------------------------------------- 输出
txt = "\n".join(out) + "\n\n" + ("ALL PASS" if ok_all else "SOME FAILED") + "\n"
io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_rules_v2.log"),
        "w", encoding="utf-8").write(txt)
print(txt)
