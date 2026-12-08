# -*- coding: utf-8 -*-
"""验证引擎的攻杀行为：
1) 对方棋块只剩一气时，必须去提；
2) 对方棋块只剩两气时，应当贴上去紧气（而不是跑到角上占大场）；
3) 自对弈一局，统计打吃手数与提子数。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY                # noqa: E402
from ai_alphabeta import AlphaBeta                          # noqa: E402

ok_all = True


def check(name, cond, extra=""):
    global ok_all
    print(("[OK] " if cond else "[FAIL] ") + name + ("  " + extra if extra else ""))
    ok_all = ok_all and cond


# ---------- 1. 提子 ----------
b = Board(9)
for c, x, y in [(BLACK, 2, 2), (BLACK, 2, 3), (WHITE, 1, 2),
                (WHITE, 1, 3), (WHITE, 2, 1), (WHITE, 2, 4), (WHITE, 3, 2)]:
    b.play(c, b.idx(x, y))
ai = AlphaBeta(WHITE, time_limit=1.5)
r = ai.search(b)
check("只剩一气的黑块，白棋去提", b.xy(r["move"]) == (3, 3), "选了 %s" % (b.xy(r["move"]),))

# ---------- 2. 紧气（围杀意愿） ----------
# 黑两子 (3,3)(3,4)，把它的气占到只剩 (3,2)(3,5) 两个，白该上去紧气
b = Board(9)
b.play(BLACK, b.idx(3, 3))
b.play(BLACK, b.idx(3, 4))
stones, _ = b.group(b.idx(3, 3))
libs = []
for s in stones:
    for q in b.neighbors[s]:
        if b.grid[q] == EMPTY and q not in libs:
            libs.append(q)
keep = {b.idx(3, 2), b.idx(3, 5)}
for p in libs:
    if p not in keep:
        b.play(WHITE, p)
b.to_move = WHITE
before = b.group(b.idx(3, 3))[1]
ai = AlphaBeta(WHITE, time_limit=2.0)
r = ai.search(b)
mv = r["move"]
after = before
if mv >= 0:
    tb = b.copy()
    tb.play(b.to_move, mv)                    # 先真落一手再量气
    for q in tb.neighbors[mv]:
        if tb.grid[q] == BLACK:
            after = min(after, tb.group(q)[1])
check("只剩两气的黑块，白棋上去紧气", before == 2 and after < before,
      "黑气 %d -> %d，白走 %s" % (before, after, b.xy(mv)))

# ---------- 3. 自对弈统计 ----------
b = Board(9)
eng = {BLACK: AlphaBeta(BLACK, time_limit=0.2), WHITE: AlphaBeta(WHITE, time_limit=0.2)}
atari = {BLACK: 0, WHITE: 0}
while b.passes < 2 and b.move_count < 300:
    c = b.to_move
    mv = eng[c].search(b)["move"]
    if mv >= 0:
        hit = False
        opp = WHITE if c == BLACK else BLACK
        for q in b.neighbors[mv]:
            if b.grid[q] == opp and b.group(q)[1] == 1:
                hit = True
        atari[c] += 1 if hit else 0
    b.play(c, mv)
total_atari = atari[BLACK] + atari[WHITE]
check("自对弈中主动打吃不少于 8 手", total_atari >= 8,
      "黑 %d 手 / 白 %d 手，提子 黑 %d / 白 %d，共 %d 手"
      % (atari[BLACK], atari[WHITE], b.captures[BLACK], b.captures[WHITE], b.move_count))

print("攻杀行为测试" + ("全部通过" if ok_all else "存在失败项"))
sys.exit(0 if ok_all else 1)
