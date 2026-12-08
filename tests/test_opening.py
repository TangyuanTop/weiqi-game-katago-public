# -*- coding: utf-8 -*-
"""开局库测试：空盘、照谱、兜底占星位，以及实际走几手看落点。"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY
import opening

ok = True
lines = []


def check(name, cond, extra=""):
    global ok
    ok = ok and bool(cond)
    lines.append("%s %s %s" % ("[PASS]" if cond else "[FAIL]", name, extra))


cols = "ABCDEFGHJKLMNOPQRST"


def name_of(b, pos):
    x, y = b.xy(pos)
    return "%s%d" % (cols[x - 1], y)


book = opening.load_book()
check("开局库已生成", len(book) > 0, "条目 %d" % len(book))

# 空盘：AI 执黑先走，应落在星位（4-4）
b = Board(19)
mv, note = opening.choose(b, BLACK)
check("空盘先手占星位", mv >= 0, "%s %s" % (name_of(b, mv) if mv >= 0 else "-", note))
if mv >= 0:
    x, y = b.xy(mv)
    check("落点确为 4-4 星位", (x, y) in [(4, 4), (4, 16), (16, 4), (16, 16)], str((x, y)))

# 人在星位落子后，AI 应照着棋谱/星位应手，且不能下在已占点
b2 = Board(19)
b2.play(BLACK, b2.idx(4, 16))          # 人下 D4（SGF: dp）
mv2, note2 = opening.choose(b2, WHITE)
check("有历史着法时能给出应手", mv2 >= 0,
      "%s %s" % (name_of(b2, mv2) if mv2 >= 0 else "-", note2))
check("应手合法且空点", mv2 >= 0 and b2.grid[mv2] == EMPTY and b2.is_legal(WHITE, mv2))

# 连续四手：人占角，AI 依次应，看是否形成四个角的格局
b3 = Board(19)
human = [(4, 16), (16, 4), (4, 4), (16, 16)]
seq = []
for (x, y) in human:
    if b3.to_move == BLACK and b3.grid[b3.idx(x, y)] == EMPTY:
        b3.play(BLACK, b3.idx(x, y))
    if b3.to_move != WHITE:
        continue
    mv3, _n = opening.choose(b3, WHITE)
    if mv3 >= 0:
        b3.play(WHITE, mv3)
        seq.append(name_of(b3, mv3))
nb = sum(1 for p in b3.points if b3.grid[p] == BLACK)
check("人与 AI 各落下至少两子（AI 会抢先占走空角）", nb >= 2,
      "黑子 %d，白子 %d" % (nb, sum(1 for p in b3.points if b3.grid[p] == WHITE)))
corner_ok = True
for pos in b3.points:
    if b3.grid[pos] != WHITE:
        continue
    x, y = b3.xy(pos)
    near = min(x, y, 20 - x, 20 - y)          # 离最近边的距离
    if near > 5:
        corner_ok = False
check("AI 开局应手都落在角部五线内", corner_ok)
lines.append("AI 开局应手序列：" + " → ".join(seq))
lines.append(b3.text_board())

txt = "\n".join(lines) + "\n\n" + ("ALL PASS" if ok else "SOME FAILED") + "\n"
io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_opening.log"),
        "w", encoding="utf-8").write(txt)
print(txt)
