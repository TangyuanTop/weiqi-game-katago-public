# -*- coding: utf-8 -*-
"""19 路整局自对弈：检查会不会提前停手、超级劫是否稳定。"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE
from ai_mcts import MCTS
import referee

b = Board(19)
passes = []
t0 = time.time()
plies = 0
while not b.finished and plies < 300:
    color = b.to_move
    res = MCTS(color=color, time_limit=0.25, komi=b.komi).search(b)
    mv, note = referee.choose(b, color, res.get("move", -1),
                              res.get("rank", []), b.last_move)
    if mv == -1:
        passes.append((plies + 1, color, note))
    ok, _cap = b.play(color, mv)
    if not ok:
        b.play(color, -1)          # 非法着法兜底：停一手
    plies += 1
    if plies % 40 == 0:
        print("第 %d 手，停手 %d 次，用时 %.0fs" % (plies, len(passes), time.time() - t0))

print("总手数 %d，停手 %d 次，总用时 %.0fs" % (plies, len(passes), time.time() - t0))
for n, c, note in passes:
    print("  停手：第 %d 手 %s %s" % (n, "黑" if c == BLACK else "白", note))
dead = b.dead_groups()
print("终局：", b.result(dead)[0], "｜死子", len(dead))