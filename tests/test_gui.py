# -*- coding: utf-8 -*-
"""tests/test_gui.py —— 图形界面冒烟测试，并截一张运行截图

用法：python tests/test_gui.py [输出图片路径]
"""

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


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "gui_shot.png"
    root = tk.Tk()
    root.geometry("1100x1010+40+20")
    app = GoGUI(root)
    root.update()
    app.time_var.set("快速 800")

    print("画布对象数：", len(app.canvas.find_all()))
    app.apply_move(app.board.idx(3, 3))        # 人（黑）落子 D4
    t0 = time.time()
    while app.ai_thinking and time.time() - t0 < 45:
        root.update()
        time.sleep(0.02)
    root.update()
    assert app.board.move_count >= 2, "AI 没有应手"
    print("AI 应手后手数：", app.board.move_count, "提示：", app.status_var.get())
    assert "KataGo" in app.status_var.get() or "胜率" in app.status_var.get(), \
        "KataGo 状态没有回填到界面：%s" % app.status_var.get()

    # 再走几手，让截图里有内容
    for (x, y) in [(7, 7), (5, 5), (3, 7)]:
        if app.board.to_move == app.human_color and not app.ai_thinking:
            app.apply_move(app.board.idx(x, y))
            t0 = time.time()
            while app.ai_thinking and time.time() - t0 < 45:
                root.update()
                time.sleep(0.02)

    try:                                   # 窗口若已被系统回收，跳过置顶，不影响截图
        root.lift()
        root.attributes("-topmost", True)
        root.update()
    except tk.TclError as exc:
        print("置顶失败（继续截图）：", exc)
    time.sleep(0.4)
    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    try:
        from PIL import ImageGrab
        # ImageGrab 只支持 PNG 文件对象；先借一个临时 BMP，再用 Pillow 转存。
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".bmp")
        os.close(fd)
        ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(tmp)
        from PIL import Image
        Image.open(tmp).save(out)
        os.remove(tmp)
        print("截图已保存：", out)
    except Exception as exc:
        print("截图失败（不影响程序本身）：", exc)
    try:
        app.close()
    except tk.TclError:
        pass
    print("GUI 冒烟测试通过")


if __name__ == "__main__":
    main()
