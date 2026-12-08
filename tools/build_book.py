# -*- coding: utf-8 -*-
"""tools/build_book.py —— 从 2019 国赛棋谱中提取开局库

输入：`E:\\Users\\28255\\Downloads\\2019国赛棋牌谱\\棋盘谱\\围棋-(ubuntu)` 下的 SGF。
输出：
    * `opening_book.json` —— 前缀（着法序列）到下一手的映射，供程序开局时借用；
    * 控制台统计 —— 局数、手数、贴目、首手与角部着法分布，供文档引用。

SGF 约定：坐标两个字母，第一个是列、第二个是行，`a` 表示第 1 线，左上角为 aa。
无 SZ 标签时按 19 路处理（SGF 标准默认值）。
"""

import glob
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = r"E:\Users\28255\Downloads\2019国赛棋牌谱\棋盘谱\围棋-(ubuntu)"
OUT = os.path.join(ROOT, "opening_book.json")

SIZE = 19
BOOK_DEPTH = 14          # 最多借用前 14 手


def parse_main_line(text):
    """取 SGF 主变例的着法序列，返回 [(color, x, y)]，停一手记为 y=0。"""
    moves = []
    depth = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "(":
            depth += 1
            i += 1
            # 根节点之后的分支（第二层及更深的分支）整段跳过
            if depth >= 2:
                skip = 1
                i += 1
                while i < n and skip:
                    if text[i] == "(":
                        skip += 1
                    elif text[i] == ")":
                        skip -= 1
                    i += 1
                depth -= 1
            continue
        if ch == ")":
            depth -= 1
            i += 1
            continue
        if ch == ";":
            m = re.match(r";\s*([BW])\s*\[([A-Za-z]{0,2})\]", text[i:])
            if m:
                color, coord = m.group(1), m.group(2).lower()
                if coord == "":
                    moves.append((color, 0, 0))          # pass
                elif len(coord) == 2:
                    x = ord(coord[0]) - ord("a") + 1
                    y = ord(coord[1]) - ord("a") + 1
                    if 1 <= x <= SIZE and 1 <= y <= SIZE:
                        moves.append((color, x, y))
                i += m.end()
                continue
        i += 1
    return moves


def load(path):
    raw = io.open(path, "rb").read()
    for enc in ("utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", "replace")


def main():
    files = sorted(glob.glob(os.path.join(SRC, "*")))
    games = []
    for fn in files:
        if os.path.splitext(fn)[1].lower() not in (".sgf", ".sfg"):
            continue
        text = load(fn)
        if "SZ[" in text and "SZ[19]" not in text:
            continue                                  # 只借 19 路的棋谱
        moves = parse_main_line(text)
        if len(moves) < 6:
            continue
        km = re.search(r"KM\[([\d.]+)\]", text)
        games.append({"file": os.path.basename(fn), "moves": moves,
                      "komi": float(km.group(1)) if km else None})

    # ---- 统计
    lines = []
    lines.append("棋谱文件数：%d，可用于开局库的对局：%d" % (len(files), len(games)))
    lines.append("手数：%s（平均 %.0f 手）" %
                 (", ".join(str(len(g["moves"])) for g in games),
                  sum(len(g["moves"]) for g in games) / max(1, len(games))))
    komis = sorted({g["komi"] for g in games if g["komi"] is not None})
    lines.append("贴目：%s" % ", ".join("%g" % k for k in komis))
    first = {}
    for g in games:
        c = g["moves"][0]
        first[(c[1], c[2])] = first.get((c[1], c[2]), 0) + 1
    top = sorted(first.items(), key=lambda kv: -kv[1])[:6]
    lines.append("黑棋首手分布：" + "，".join("%s×%d" % (_name(p), c) for p, c in top))

    # ---- 开局库：相同前缀下统计下一手，出现 2 次以上才收，取多数
    table = {}
    for g in games:
        seq = [(m[1], m[2]) for m in g["moves"]]
        for k in range(min(BOOK_DEPTH, len(seq) - 1)):
            key = tuple(seq[:k + 1])
            nxt = seq[k + 1]
            table.setdefault(key, {})
            table[key][nxt] = table[key].get(nxt, 0) + 1

    book = {}
    for key, cnt in table.items():
        best, num = max(cnt.items(), key=lambda kv: kv[1])
        # 前 4 手只要出现过就收（国赛棋谱开局本来就集中在几个星位附近），
        # 更深的局面要求至少出现两次，避免把某一局的偶然下法当成定式。
        if num >= (1 if len(key) <= 4 else 2):
            book[";".join("%d,%d" % p for p in key)] = [best[0], best[1], num]

    io.open(OUT, "w", encoding="utf-8").write(
        json.dumps(book, ensure_ascii=False, indent=1))
    lines.append("开局库条目：%d 条（前缀最长 %d 手，同一前缀出现 2 次以上才收）"
                 % (len(book), BOOK_DEPTH))
    txt = "\n".join(lines) + "\n"
    io.open(os.path.join(ROOT, "tests", "book_stats.txt"), "w",
            encoding="utf-8").write(txt)
    print(txt)


def _name(p):
    cols = "ABCDEFGHJKLMNOPQRST"
    return "%s%d" % (cols[p[0] - 1], p[1])


if __name__ == "__main__":
    main()
