# -*- coding: utf-8 -*-
"""main.py —— 程序入口

用法：
    python main.py                    启动图形界面
    python main.py --cli              命令行对局（无图形环境下使用）
"""

import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def run_cli(argv=None):
    """极简命令行对局：输入 D4 这样的坐标落子，输入 pass 停一手。"""
    from goboard import Board, BLACK, WHITE, EMPTY
    from ai_mcts import MCTS
    from ai_alphabeta import AlphaBeta
    from katago_engine import KataGoEngine
    import referee

    def legal_or_pass(color, pos):
        return (pos == -1 or
                (board.is_legal(color, pos) and
                 not board.is_repetition(color, pos)))

    ap = argparse.ArgumentParser(description="围棋命令行对局")
    ap.add_argument("--engine", choices=("katago", "mcts", "alphabeta"),
                    default="katago")
    ap.add_argument("--visits", type=int, default=800,
                    help="KataGo 每手访问次数")
    ap.add_argument("--time", type=float, default=2.0,
                    help="MCTS/α-β 每手思考秒数")
    args = ap.parse_args(argv)

    cols = "ABCDEFGHJKLMNOPQRST"
    board = Board(19)                    # 国赛固定 19 路
    if args.engine == "katago":
        ai = KataGoEngine(visits=args.visits)
    elif args.engine == "mcts":
        ai = MCTS(WHITE, time_limit=args.time)
    else:
        ai = AlphaBeta(WHITE, depth=8, width=12, time_limit=args.time)
    try:
        print("围棋（19 路，中国规则，白贴 7.5 目，引擎 %s）。"
              "你执黑，输入如 D4；pass 停一手；quit 退出。" % args.engine)
        while not board.finished:
            print()
            print(board.text_board())
            if board.to_move == BLACK:
                cmd = input("你的着法> ").strip()
                if cmd.lower() in ("quit", "exit"):
                    return
                if cmd.lower() in ("pass", "p"):
                    board.play(BLACK, -1)
                    continue
                try:
                    x = cols.index(cmd[0].upper()) + 1
                    y = int(cmd[1:])
                    pos = board.idx(x, y)
                except Exception:
                    print("坐标格式不对，例：D4")
                    continue
                if not legal_or_pass(BLACK, pos):
                    print("非法着法")
                    continue
                board.play(BLACK, pos)
            else:
                print("AI 思考中…")
                res = ai.search(board)
                move = res.get("move", -1)
                note = ""
                if args.engine != "katago":
                    move, note = referee.choose(
                        board, WHITE, move, res.get("rank", []), board.last_move)
                else:
                    if not legal_or_pass(WHITE, move):
                        move = -1
                    wr = res.get("winrate", float("nan"))
                    lead = res.get("score_lead", float("nan"))
                    note = "KataGo 胜率 %.1f%%，目差 %+.1f" % (wr * 100, lead)
                if note:
                    print("（%s）" % note)
                ok, _ = board.play(WHITE, move)
                if not ok:
                    print("AI 着法未能落子，改为停一手")
                    board.play(WHITE, -1)
        print(board.text_board())
        dead = board.dead_groups()
        print("终局：", board.result(dead)[0])
    finally:
        if hasattr(ai, "stop"):
            ai.stop()


def main():
    if "--cli" in sys.argv:
        run_cli([x for x in sys.argv[1:] if x != "--cli"])
        return
    import tkinter as tk
    from gui import GoGUI

    root = tk.Tk()
    app = GoGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()
