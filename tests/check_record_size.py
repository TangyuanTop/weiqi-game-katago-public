# -*- coding: utf-8 -*-
"""判断这批 2019 国赛围棋棋谱的路数：解析 SGF 着法坐标，取最大坐标字母。"""
import glob
import io
import os
import re

d = r"E:\Users\28255\Downloads\2019国赛棋牌谱\棋盘谱\围棋-(ubuntu)"
rows = []
for fn in sorted(glob.glob(os.path.join(d, "*"))):
    ext = os.path.splitext(fn)[1].lower()
    if ext not in (".sgf", ".sfg", ".txt"):
        continue
    txt = io.open(fn, encoding="utf-8", errors="replace").read()
    moves = re.findall(r"[BW]\[([a-s]{2})\]", txt)
    if not moves:
        rows.append((os.path.basename(fn), 0, "-", "-", "无着法坐标"))
        continue
    letters = [m[0] for m in moves] + [m[1] for m in moves]
    hi = max(letters)
    # 路数下限 = 最大字母序号 + 1（a=1）
    rows.append((os.path.basename(fn), len(moves), hi, ord(hi) - ord("a") + 1,
                 "SZ 标签：" + ("有 " + re.search(r"SZ\[(\d+)\]", txt).group(1)
                                if re.search(r"SZ\[(\d+)\]", txt) else "无（SGF 默认 19 路）")))

w = max(len(r[0]) for r in rows)
out = []
for name, n, hi, need, note in rows:
    out.append("%-*s  手数 %3d  最大坐标字母 %s  至少需要 %s 路  %s" % (w, name, n, hi, need, note))
print("\n".join(out))
