# -*- coding: utf-8 -*-
"""render.py —— 把棋盘渲染成 PNG 图片（用于"导出图片"与文档配图）"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

from goboard import BLACK, WHITE, EMPTY

COLS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"
STARS = {
    9: [(3, 3), (3, 7), (7, 3), (7, 7), (5, 5)],
    13: [(4, 4), (4, 10), (10, 4), (10, 10), (7, 7)],
    19: [(4, 4), (4, 10), (4, 16), (10, 4), (10, 10), (10, 16),
         (16, 4), (16, 10), (16, 16)],
}


def _font(size):
    for name in ("msyh.ttc", "simhei.ttf", "simsun.ttc"):
        path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wood(size, seed=7):
    rng = random.Random(seed)
    img = Image.new("RGB", (size, size), (227, 185, 107))
    d = ImageDraw.Draw(img)
    for y in range(size):
        t = y / max(1, size)
        d.line([(0, y), (size, y)],
               fill=(int(228 - 20 * t), int(186 - 16 * t), int(108 - 14 * t)))
    for _ in range(28):
        y0 = rng.randrange(size)
        amp = rng.uniform(0.6, 2.4)
        phase = rng.random() * 6
        color = (207, 167, 99) if rng.random() < 0.5 else (237, 203, 142)
        pts = [(x, y0 + amp * math.sin(x / 70.0 + phase))
               for x in range(0, size + 8, 8)]
        d.line(pts, fill=color, width=1)
    return img


def _stone(d, cx, cy, r, color):
    d.ellipse([cx - r * 0.98 + r * 0.10, cy - r * 0.98 + r * 0.13,
               cx + r * 0.98 + r * 0.10, cy + r * 0.98 + r * 0.13],
              fill=(132, 100, 55))
    if color == BLACK:
        c0, c1 = (92, 95, 102), (10, 10, 12)
        edge = (0, 0, 0)
    else:
        c0, c1 = (255, 255, 255), (203, 201, 193)
        edge = (150, 147, 138)
    steps = max(4, int(r))
    for i in range(steps, 0, -1):
        t = i / steps
        col = tuple(int(c0[k] + (c1[k] - c0[k]) * t) for k in range(3))
        rr = r * t
        ox = -r * 0.16 * (1 - t)
        oy = -r * 0.18 * (1 - t)
        d.ellipse([cx + ox - rr, cy + oy - rr, cx + ox + rr, cy + oy + rr], fill=col)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=edge, width=max(1, int(r * 0.05)))


def render_board(board, path, cell=52, margin=46, show_numbers=False,
                 title=None, scale=2):
    """渲染棋盘图片并保存到 path。"""
    size = board.size
    inner = int(cell * (size - 1))
    title_h = 54 if title else 0
    W = inner + margin * 2
    H = inner + margin * 2 + title_h
    W2, H2 = W * scale, H * scale

    img = Image.new("RGB", (W2, H2), (238, 235, 228))
    draw = ImageDraw.Draw(img)
    wood = _wood(W2, seed=size * 13 + 5)
    img.paste(wood, (0, title_h * scale))

    m = margin * scale
    cell2 = cell * scale
    end = m + inner * scale

    draw.rectangle([m - 10 * scale, m + title_h * scale - 10 * scale,
                    end + 10 * scale, end + title_h * scale + 10 * scale],
                   outline=(122, 82, 32), width=2 * scale)

    off = title_h * scale
    # 网格
    for i in range(size):
        p = m + i * cell2
        draw.line([(m, p + off), (end, p + off)], fill=(109, 74, 31), width=max(1, scale))
        draw.line([(p, m + off), (p, end + off)], fill=(109, 74, 31), width=max(1, scale))
    draw.rectangle([m, m + off, end, end + off], outline=(80, 52, 20), width=2 * scale)

    # 星位
    star_r = 4 * scale
    for (x, y) in STARS.get(size, []):
        px = m + (x - 1) * cell2
        py = m + (y - 1) * cell2 + off
        draw.ellipse([px - star_r, py - star_r, px + star_r, py + star_r],
                     fill=(74, 50, 18))

    # 坐标
    f = _font(int(cell * 0.42 * scale))
    for i in range(size):
        px = m + i * cell2
        draw.text((px, m - 26 * scale + off), COLS[i], font=f, fill=(90, 62, 28), anchor="mm")
        draw.text((px, end + 26 * scale + off), COLS[i], font=f, fill=(90, 62, 28), anchor="mm")
        py = m + i * cell2 + off
        draw.text((m - 28 * scale, py), str(i + 1), font=f, fill=(90, 62, 28), anchor="mm")
        draw.text((end + 28 * scale, py), str(i + 1), font=f, fill=(90, 62, 28), anchor="mm")

    # 棋子
    r = cell2 * 0.46
    for p in board.points:
        v = board.grid[p]
        if v == EMPTY:
            continue
        x, y = board.xy(p)
        _stone(draw, m + (x - 1) * cell2, m + (y - 1) * cell2 + off, r, v)

    # 最后一手
    if board.last_move >= 0:
        x, y = board.xy(board.last_move)
        cx = m + (x - 1) * cell2
        cy = m + (y - 1) * cell2 + off
        rr = r * 0.26
        draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(214, 69, 65))

    # 手数
    if show_numbers:
        numbers = {}
        for i, rec in enumerate(board.history, 1):
            if rec["pos"] >= 0:
                numbers[rec["pos"]] = i
        fn = _font(int(cell * 0.4 * scale))
        for p, n in numbers.items():
            x, y = board.xy(p)
            cx = m + (x - 1) * cell2
            cy = m + (y - 1) * cell2 + off
            color = (245, 245, 245) if board.grid[p] == BLACK else (30, 30, 30)
            draw.text((cx, cy), str(n), font=fn, fill=color, anchor="mm")

    # 标题
    if title:
        ft = _font(int(26 * scale))
        draw.text((W2 // 2, 26 * scale), title, font=ft, fill=(45, 45, 48), anchor="mm")

    if scale != 1:
        img = img.resize((W, H), Image.LANCZOS)
    img.save(path)


def render_position(board, cell=52, margin=46, show_numbers=False, title=None):
    """返回 PIL.Image（不落盘），供组合图使用。"""
    import tempfile
    tmp = os.path.join(tempfile.gettempdir(), "go_render_tmp.png")
    render_board(board, tmp, cell=cell, margin=margin,
                 show_numbers=show_numbers, title=title, scale=2)
    im = Image.open(tmp)
    im.load()
    os.remove(tmp)
    return im
