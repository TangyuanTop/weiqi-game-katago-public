# -*- coding: utf-8 -*-
"""sgf.py —— SGF 棋谱的导出与读取（仅支持本程序用到的子集）

SGF 坐标：左上角为 aa，横坐标在前、纵坐标在后，字母 a~z 表示 1~26。
例：9 路棋盘 D4 -> dd。
"""

import re

from goboard import BLACK, WHITE


def _coord(i):
    return chr(ord("a") + i - 1)


def to_sgf(board, black_name="Black", white_name="White", result=""):
    """把当前棋盘的历史着法导出为 SGF 文本。"""
    head = ["(;GM[1]FF[4]CA[UTF-8]AP[GoAI:1.0]",
            "SZ[%d]KM[%g]PB[%s]PW[%s]RE[%s]"
            % (board.size, board.komi, black_name, white_name, result)]
    body = []
    for rec in board.history:
        color = "B" if rec["color"] == BLACK else "W"
        if rec["pos"] == -1:
            body.append(";%s[]" % color)
        else:
            x, y = board.xy(rec["pos"])
            body.append(";%s[%s%s]" % (color, _coord(x), _coord(y)))
    return "".join(head) + "\n" + "".join(body) + ")\n"


def parse_sgf(text):
    """解析 SGF，返回 (size, komi, [(color, x, y) 或 (color, None, None)])。"""
    m = re.search(r"SZ\[(\d+)\]", text)
    size = int(m.group(1)) if m else 9
    m = re.search(r"KM\[([\d.]+)\]", text)
    komi = float(m.group(1)) if m else 7.5

    moves = []
    for color, a, b in re.findall(r";\s*([BW])\s*\[([a-z]?)([a-z]?)\]", text):
        c = BLACK if color == "B" else WHITE
        if not a:
            moves.append((c, None, None))
        else:
            moves.append((c, ord(a) - ord("a") + 1, ord(b) - ord("a") + 1))
    return size, komi, moves
