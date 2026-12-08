# -*- coding: utf-8 -*-
"""界面级回归：模拟长局中第 57 手落子，确认 KataGo 白棋确实应手。

用法：
    python tests/check_katago_late_game.py

这条脚本复现截图中的症状：历史很长时若 AI 快照丢失历史，
KataGo 会把当前盘当成空盘，选择已有棋子的开局点，本地复核失败后停一手。
"""

import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk

from goboard import Board, BLACK, WHITE
from gui import GoGUI


def seed_board(moves=56):
    """构造黑白交替的 56 手合法对局。"""
    rng = random.Random(20261208)
    board = Board(19)
    while board.move_count < moves:
        legal = [p for p in board.legal_moves(board.to_move)
                 if not board.is_repetition(board.to_move, p)]
        if not legal:
            board.play(board.to_move, -1)
            continue
        board.play(board.to_move, rng.choice(legal))
    return board


def main():
    root = tk.Tk()
    root.withdraw()
    app = GoGUI(root)
    try:
        app.board = seed_board(56)
        app.human_color = BLACK
        app.ai_color = WHITE
        app.game_over = False
        app.ai_thinking = False
        app.generation += 1
        app.engine_var.set("KataGo 神经网络")
        app.time_var.set("快速 800")
        app.redraw()
        app.update_info()

        assert app.board.move_count == 56
        assert app.board.to_move == BLACK
        legal = [p for p in app.board.legal_moves(BLACK)
                 if not app.board.is_repetition(BLACK, p)]
        assert legal, "第 57 手没有合法点"
        move57 = legal[0]
        print("[1] 第 57 手黑棋选择：", app.pos_name(move57))
        app.apply_move(move57)
        assert app.board.move_count == 57
        assert app.board.to_move == WHITE

        deadline = time.time() + 45
        while app.ai_thinking and time.time() < deadline:
            root.update()
            time.sleep(0.02)
        root.update()
        print("[2] AI 状态：", app.status_var.get())
        print("[3] 手数：", app.board.move_count, "轮到：",
              "黑" if app.board.to_move == BLACK else "白")
        assert not app.ai_thinking, "KataGo 超时没有完成"
        assert app.board.move_count == 58, "白棋没有落子，手数停在 %d" % app.board.move_count
        assert "停一手" not in app.status_var.get(), \
            "白棋仍然被错误地停一手：%s" % app.status_var.get()
        assert "出错" not in app.status_var.get(), \
            "白棋应手报错：%s" % app.status_var.get()
        assert app.board.to_move == BLACK
        print("ALL PASS: 第 57 手后 KataGo 白棋正常应手")
        return 0
    finally:
        app.close()


if __name__ == "__main__":
    raise SystemExit(main())
