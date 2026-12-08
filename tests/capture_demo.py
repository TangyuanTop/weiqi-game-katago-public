# -*- coding: utf-8 -*-
"""tests/capture_demo.py —— 载入棋谱到界面中段并截图，用于文档配图

用法：python tests/capture_demo.py demo_game.sgf 60 图1_程序界面.png
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

import tkinter as tk

from goboard import Board, BLACK, WHITE
from gui import GoGUI
from ai_mcts import MCTS
import sgf

from PIL import ImageGrab


def grab_client(root, path):
    """按窗口客户区的物理坐标截图（高分屏下比 winfo_rootx 更准）。"""
    import ctypes
    from ctypes import wintypes
    hwnd = ctypes.windll.user32.GetAncestor(root.winfo_id(), 2)   # GA_ROOT
    rect = wintypes.RECT()
    ctypes.windll.user32.GetClientRect(hwnd, ctypes.byref(rect))
    pt = wintypes.POINT(0, 0)
    ctypes.windll.user32.ClientToScreen(hwnd, ctypes.byref(pt))
    box = (pt.x, pt.y, pt.x + rect.right, pt.y + rect.bottom)
    ImageGrab.grab(bbox=box, all_screens=True).save(path)


def main():
    sgf_path = sys.argv[1] if len(sys.argv) > 1 else "demo_game.sgf"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    out = sys.argv[3] if len(sys.argv) > 3 else "gui_demo.png"

    with open(sgf_path, encoding="utf-8") as f:
        size, komi, _initial_black, _initial_white, moves = sgf.parse_sgf(f.read())
    board = Board(size, komi)
    for color, x, y in moves[:n]:
        board.play(color, -1 if x is None else board.idx(x, y))

    root = tk.Tk()
    root.geometry("1060x810+20+10")
    app = GoGUI(root)
    app.size_var.set("%d 路" % size)
    app.board_size = size
    app.board = board
    app.cell = (app.CANVAS - 2 * app.MARGIN) / (size - 1)
    app.human_color = board.to_move
    app.ai_color = 3 - board.to_move
    app.redraw()
    app.update_info()

    engine = MCTS(board.to_move, time_limit=2.0, komi=komi)
    res = engine.search(board)
    res["engine"] = "MCTS 蒙特卡洛"
    app.show_analysis(res)
    if res["move"] != -1:
        board.play(board.to_move, res["move"])
        app.status_var.set("AI 落子 %s｜用时 %.1fs｜模拟 %d 局"
                           % (app.pos_name(res["move"]), res["elapsed"], res["simulations"]))
    app.redraw()
    app.update_info()

    root.lift()
    root.attributes("-topmost", True)
    root.update()
    time.sleep(0.8)
    grab_client(root, out)
    root.destroy()
    print("已保存", out)


if __name__ == "__main__":
    main()
