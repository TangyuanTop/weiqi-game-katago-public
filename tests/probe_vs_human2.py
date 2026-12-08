# -*- coding: utf-8 -*-
"""人机对局探针：模拟"人"在局部连片压上，看 AI 是否贴身、是否提子。

输出：
    * AI 每手与"人"上一手的曼哈顿距离（前 20 手）
    * AI 贴身（距离 <= 2）的比例
    * 双方提子数
"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from goboard import Board, BLACK, WHITE, EMPTY
from ai_alphabeta import AlphaBeta
import aitactics

SIZE = 9


def dist(a, b, W):
    return abs(a % W - b % W) + abs(a // W - b // W)


def human_move(board, color):
    """模拟人：在 AI 上一手附近贴着下（尽量紧气），实在没有就下中央附近。"""
    opp = WHITE if color == BLACK else BLACK
    last = board.last_move
    cand = []
    if last >= 0 and board.grid[last] == opp:
        stones, _ = board.group(last)
        for s in stones:
            for q in board.neighbors[s]:
                if board.grid[q] == EMPTY:
                    cand.append(q)
    c = (SIZE // 2 + 1) * board.W + (SIZE // 2 + 1)
    if c not in cand and board.grid[c] == EMPTY:
        cand.append(c)
    best, best_libs = -1, 99
    for p in cand:
        if not board.is_legal(color, p):
            continue
        b2 = board.copy()
        b2.play(color, p)
        libs = 0
        for s in board.points:
            pass
        if b2.grid[last] == opp if last >= 0 else False:
            libs = len(b2._libs_of(b2.group(last)[0]))
        else:
            libs = 0
        if libs < best_libs:
            best_libs, best = libs, p
    return best


board = Board(SIZE)
board.play(BLACK, (SIZE // 2 + 1) * board.W + (SIZE - 2))    # AI 开局一手

dists = []
tactics = 0
log = []
for move_no in range(1, 81):
    if board.finished:
        break
    color = board.to_move
    if color == WHITE:                     # 人
        mv = human_move(board, WHITE)
        if mv < 0:
            board.play(WHITE, -1)
            continue
        board.play(WHITE, mv)
        log.append("人 %s" % (board.xy(mv),))
    else:                                  # AI
        eng = AlphaBeta(color=BLACK, depth=8, width=12, time_limit=1.0, komi=7.5)
        res = eng.search(board)
        raw = res.get("move", -1)
        mv, note = aitactics.choose(board, BLACK, raw, board.last_move)
        if note:
            tactics += 1
        if mv < 0:
            board.play(BLACK, -1)
            log.append("AI 停一手")
            continue
        cap_before = board.captures[BLACK]
        ok, cap = board.play(BLACK, mv)
        if not ok:
            board.play(BLACK, -1)
            continue
        d = dist(mv, board.history[-2]["pos"], board.W) if len(board.history) >= 2 else -1
        if d >= 0:
            dists.append(d)
        log.append("AI %s（距人上一手 %d，提 %d）%s"
                   % (board.xy(mv), d, cap, note))

near = sum(1 for d in dists if d <= 2)
out = []
out.append("前 20 手：")
out += log[:40]
out.append("")
out.append("AI 与'人'上一手的距离：%s" % dists[:20])
out.append("贴身(<=2)比例：%d/%d = %.0f%%" % (near, len(dists), 100.0 * near / max(1, len(dists))))
out.append("AI 提子：%d 子；人提子：%d 子" % (board.captures[BLACK], board.captures[WHITE]))
out.append("局部战术覆盖次数：%d" % tactics)
out.append("总手数：%d" % board.move_count)

txt = "\n".join(out) + "\n"
io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe_vs_human2.log"),
        "w", encoding="utf-8").write(txt)
print(txt)
