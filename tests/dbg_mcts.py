# -*- coding: utf-8 -*-
"""调试：打印根结点子结点的访问次数、胜率、先验。"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ai_mcts
from goboard import Board, BLACK

b = Board(19)
orig = ai_mcts.MCTS._summary


def patched(self, root, it, el):
    print("迭代 %d 次，用时 %.2fs，子结点 %d 个" % (it, el, len(root.children)))
    top = sorted(root.children, key=lambda n: -n.visits)[:10]
    for n in top:
        wr = n.wins / n.visits if n.visits else 0.0
        print("  %-6s visits=%-4d 胜率=%.2f 先验=%+.2f"
              % (b.xy(n.move), n.visits, wr, n.prior))
    return orig(self, root, it, el)


ai_mcts.MCTS._summary = patched
res = ai_mcts.MCTS(color=BLACK, time_limit=1.0).search(b)
print("选择：", b.xy(res["move"]))