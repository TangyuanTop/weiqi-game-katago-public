# -*- coding: utf-8 -*-
"""重新截取界面图：强制窗口到前台并多等一会，减少抓到空白帧的概率。"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:                                  # 让截图坐标与屏幕物理像素一致（高分屏）
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

import tkinter as tk

from gui import GoGUI

out = sys.argv[1] if len(sys.argv) > 1 else "gui_shot.png"
root = tk.Tk()
root.geometry("1090x990+60+20")
app = GoGUI(root)
root.update()
root.deiconify()
try:
    root.attributes("-topmost", True)
    root.focus_force()
except tk.TclError:
    pass

for (x, y) in [(3, 3), (7, 7), (5, 5)]:
    if app.board.to_move == app.human_color and not app.ai_thinking:
        app.apply_move(app.board.idx(x, y))
        t0 = time.time()
        while app.ai_thinking and time.time() - t0 < 15:
            root.update()
            time.sleep(0.02)

for _ in range(30):
    root.update()
    time.sleep(0.05)

x, y = root.winfo_rootx(), root.winfo_rooty()
w, h = root.winfo_width(), root.winfo_height()
print("窗口位置", x, y, w, h)
from PIL import ImageGrab
img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
img.save(out)

# 统计非白像素占比，判断是不是抓到空白帧
px = img.convert("RGB").load()
nonwhite = 0
for i in range(0, w, 7):
    for j in range(0, h, 7):
        r, g, b = px[i, j]
        if r < 245 or g < 245 or b < 245:
            nonwhite += 1
print("非白像素采样数：", nonwhite)
try:
    root.destroy()
except tk.TclError:
    pass