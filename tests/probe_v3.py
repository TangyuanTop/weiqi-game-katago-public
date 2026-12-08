# -*- coding: utf-8 -*-
"""升级后的对局探针：看开局落点、是否被对手一手牵着走、每手耗时。"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY
from ai_mcts import MCTS
import referee

b = Board(19)


def ai_move(color, limit):
    t0 = time.time()
    res = MCTS(color=color, time_limit=limit, komi=b.komi).search(b)
    mv, note = referee.choose(b, color, res.get("move", -1),
                              res.get("rank", []), b.last_move)
    return mv, note, time.time() - t0


print("== 开局第一步 ==")
mv, note, el = ai_move(BLACK, 1.0)
print("黑第一手：%s  用时 %.2fs  %s" % (b.xy(mv), el, note))
b.play(BLACK, mv)

# 模拟一个"乱下"的对手：专挑一二线的点，看 AI 会不会跟着往下爬
rng = __import__("random").Random(7)
edge = [p for p in b.points
        if b.grid[p] == EMPTY and min(b.xy(p)[0] - 1, b.size - b.xy(p)[0],
                                      b.xy(p)[1] - 1, b.size - b.xy(p)[1]) <= 1]
follow = 0
total = 0
times = []
for _ in range(8):
    opp = rng.choice(edge)
    if not b.is_legal(WHITE, opp):
        continue
    b.play(WHITE, opp)
    mv, note, el = ai_move(BLACK, 0.6)
    times.append(el)
    if mv >= 0:
        dx = abs(b.xy(mv)[0] - b.xy(opp)[0])
        dy = abs(b.xy(mv)[1] - b.xy(opp)[1])
        total += 1
        if max(dx, dy) <= 3:
            follow += 1
    b.play(BLACK, mv if mv >= 0 else -1)

print("== 对手连下 8 手小棋 ==")
print("AI 里贴着对手（3 格内）应的比例：%d/%d" % (follow, total))
print("每手耗时：平均 %.2fs  最长 %.2fs" % (sum(times) / len(times), max(times)))
print(b.text_board())