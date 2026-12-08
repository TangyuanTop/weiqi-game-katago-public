# -*- coding: utf-8 -*-
"""tests/test_katago.py —— 不启动界面的 KataGo GTP 自检。

用法：
    python tests/test_katago.py
    python tests/test_katago.py --visits 200

没有本机 KataGo 时明确报 SKIP，不会伪造引擎结果。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE
from katago_engine import KataGoEngine


def main():
    visits = 1200
    if "--visits" in sys.argv:
        visits = int(sys.argv[sys.argv.index("--visits") + 1])
    engine = KataGoEngine(visits=visits, timeout=60)
    if not engine.available:
        print("SKIP:", engine.environment_hint().replace("\n", " | "))
        return 2
    board = Board(19)
    # 一个正常开局局面：黑 D4，白 Q16，黑 Q4，轮白走。
    for color, xy in ((BLACK, (4, 4)), (WHITE, (16, 16)), (BLACK, (16, 4))):
        assert board.play(color, board.idx(*xy))[0]
    try:
        result = engine.genmove(board, WHITE)
    finally:
        engine.stop()
    print("engine:", result["engine"])
    print("move:", result["move"], "visits:", result["visits"],
          "winrate:", result["winrate"], "scoreLead:", result["score_lead"])
    print("elapsed:", round(result["elapsed"], 2), "s")
    for move, n, wr, lead, pv in result["rank"]:
        name = "pass" if move < 0 else "%s%d" % (
            "ABCDEFGHJKLMNOPQRST"[board.xy(move)[0] - 1],
            board.xy(move)[1],
        )
        print("  %4s visits=%d wr=%.4f lead=%+.2f" % (name, n, wr, lead))
    if result["move"] < 0:
        print("FAIL: KataGo 在空棋盘阶段不应直接 pass")
        return 1
    if not board.is_legal(WHITE, result["move"]):
        print("FAIL: KataGo 着法未通过本程序规则复核")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

