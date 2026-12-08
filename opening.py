# -*- coding: utf-8 -*-
"""opening.py —— 开局库

棋谱来源：2019 年全国大学生计算机博弈大赛围棋项目的对局（GoGui 导出的 SGF，
棋盘 19 路、贴目 6.5 或 7.5 目）。`tools/build_book.py` 从这些棋谱里按"着法序列前缀"
统计下一手，生成 `opening_book.json`；程序开局时优先照谱走，谱上没有的局面前几手
退回到"占星位"的通用下法。

这么做的道理很直接：纯搜索在 19 路空盘上前几手几乎等价，谁先占住四个角的星位，
谁的中盘就轻松；而国赛棋谱里的程序开局几乎全部落在星位附近，直接借用比自己瞎搜更靠谱。
"""

import json
import os
import random

from goboard import BLACK, WHITE, EMPTY

BOOK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "opening_book.json")
STAR_MAX_MOVE = 12          # 前 12 手之内才用"占星位"兜底

_BOOK = None


def load_book():
    global _BOOK
    if _BOOK is None:
        try:
            with open(BOOK_PATH, encoding="utf-8") as f:
                _BOOK = json.load(f)
        except Exception:
            _BOOK = {}
    return _BOOK


def _key(board):
    seq = []
    for rec in board.history:
        if rec["pos"] >= 0:
            x, y = board.xy(rec["pos"])
            seq.append("%d,%d" % (x, y))
    return ";".join(seq)


def book_move(board, color):
    """照棋谱走：前缀命中且着法合法才返回，否则 -1。"""
    if not board.history:
        return -1
    book = load_book()
    mv = book.get(_key(board))
    if not mv:
        return -1
    x, y, _n = mv
    if not (1 <= x <= board.size and 1 <= y <= board.size):
        return -1
    pos = board.idx(x, y)
    if not board.is_legal(color, pos) or board.is_repetition(color, pos):
        return -1
    return pos


def star_points(size=19):
    """星位坐标：19 路取 4-4、10-10；9 路取 3-3、5-5。"""
    if size >= 19:
        k = 4
        c = 10
        pts = [(k, k), (size + 1 - k, k), (k, size + 1 - k), (size + 1 - k, size + 1 - k),
               (c, c), (k, c), (c, k), (size + 1 - k, c), (c, size + 1 - k)]
    else:
        k = 3
        c = (size + 1) // 2
        pts = [(k, k), (size + 1 - k, k), (k, size + 1 - k), (size + 1 - k, size + 1 - k),
               (c, c)]
    return pts


def star_move(board, color):
    """空盘开局兜底：占一个空着的星位，优先离对方上一手远的角（先占大场）。"""
    if board.move_count > STAR_MAX_MOVE:
        return -1
    last = board.last_move
    lx, ly = board.xy(last) if last >= 0 else (0, 0)
    cand = []
    for (x, y) in star_points(board.size):
        pos = board.idx(x, y)
        if (board.grid[pos] == EMPTY and board.is_legal(color, pos)
                and not board.is_repetition(color, pos)):
            d = abs(x - lx) + abs(y - ly)
            cand.append((d, pos))
    if not cand:
        return -1
    far = max(d for d, _ in cand)
    best = [pos for d, pos in cand if d == far]
    return best[0]


def choose(board, color):
    """返回 (着法, 说明)；不在开局范围内返回 (-1, "")。"""
    mv = book_move(board, color)
    if mv >= 0:
        return mv, "开局库：沿用 2019 国赛棋谱"
    mv = star_move(board, color)
    if mv >= 0:
        return mv, "开局：占星位（借鉴国赛棋谱的开局习惯）"
    return -1, ""
