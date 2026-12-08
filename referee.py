# -*- coding: utf-8 -*-
"""referee.py —— 决策裁判层

搜索引擎只回答"这一手在哪里"，真正出手前还要过一道规则与全局判断的裁判：

    1. 超级劫过滤：会造成整盘同形重复（三劫循环、长生劫）的着法一律不合法，
       改用引擎候选表里的下一手；
    2. 局部战术：能提子、能把对方打成 1 气时优先，沿用 aitactics；
    3. 停手判定：盘上没有可吃之棋、没有大场可占、空点都成了确定地或单官，
       主动停一手，不再无脑填单官、填自己的眼；
    4. 脱先判断：对方上一手是"小棋"（一二线、下在自家空里），而引擎还贴着
       它应，就改去占大场——不再被对手一手牵着走；
    5. 收官排序：盘上只剩不多空点时，按"这一手值多少目"挑最大的一手。
"""

import aitactics

BLACK, WHITE, EMPTY = 1, 2, 0


def _opp(color):
    return WHITE if color == BLACK else BLACK


def _chebyshev(board, a, b):
    ax, ay = board.xy(a)
    bx, by = board.xy(b)
    return max(abs(ax - bx), abs(ay - by))


def _all_groups(board):
    """列出所有棋块：(点列表, 气数, 颜色)。"""
    g = board.grid
    seen = set()
    out = []
    for p in board.points:
        if g[p] in (BLACK, WHITE) and p not in seen:
            stones, libs = board.group(p)
            for s in stones:
                seen.add(s)
            out.append((stones, libs, g[p]))
    return out


# ----------------------------------------------------------------------
# 全局价值：什么算大场
# ----------------------------------------------------------------------
def big_value(board, p, color):
    """一个空点的"大场价值"：三四线为主，空地加分，空角星位最高。"""
    g = board.grid
    s = board.size
    x, y = board.xy(p)
    d = min(x - 1, s - x, y - 1, s - y)
    if d == 0:
        v = -10.0                      # 一线基本不算棋
    elif d == 1:
        v = 4.0
    elif d == 2:
        v = 22.0                       # 三线
    elif d == 3:
        v = 30.0                       # 四线
    elif d == 4:
        v = 18.0
    else:
        v = 6.0

    near = 0
    for q in board.points:
        if g[q] != EMPTY:
            qx, qy = board.xy(q)
            if max(abs(qx - x), abs(qy - y)) <= 3:
                near += 1
    v += max(0, 14 - 2 * near)         # 附近越空越值钱
    if s >= 13:
        if x in (4, s - 3) and y in (4, s - 3):
            v += 20.0                  # 空角星位
        elif (x == s // 2 + 1 and y in (4, s - 3)) or \
             (y == s // 2 + 1 and x in (4, s - 3)):
            v += 10.0                  # 边星
    return v


def best_big_point(board, color):
    """全盘挑一个最大的大场；没有合适的返回 -1。"""
    g = board.grid
    best, best_v = -1, 0.0
    for p in board.points:
        if g[p] != EMPTY or board.is_eye(p, color):
            continue
        v = big_value(board, p, color)
        if (v > best_v and board.is_legal(color, p)
                and not board.is_repetition(color, p)):
            best_v, best = v, p
    return best


# ----------------------------------------------------------------------
# 脱先：判断对方上一手是不是小棋
# ----------------------------------------------------------------------
def is_small_move(board, color, last_opp):
    """对方上一手是否"小棋"：一二线，或落在自家空里。"""
    if last_opp < 0:
        return False
    g = board.grid
    if g[last_opp] != _opp(color):
        return False
    x, y = board.xy(last_opp)
    d = min(x - 1, board.size - x, y - 1, board.size - y)
    if d <= 1:
        return True                    # 一二线，价值低
    stones, _libs = board.group(last_opp)
    if len(stones) >= 4:
        return False                   # 已经是有规模的棋，不能随便脱先
    opp_near = 0
    for p in board.points:
        if g[p] == _opp(color):
            px, py = board.xy(p)
            if max(abs(px - x), abs(py - y)) <= 3:
                opp_near += 1
    return opp_near <= 2               # 附近几乎没有对手的棋，等于下在自家空里


# ----------------------------------------------------------------------
# 收官：这一手值多少目
# ----------------------------------------------------------------------
def territory_delta(board, color, p):
    """走这一手后，自己与对方的目数差变化多少（按数子法）。"""
    b2 = board.copy()
    ok, _cap = b2.play(color, p)
    if not ok:
        return None
    b1, w1 = board.score()
    b2s, w2s = b2.score()
    if color == BLACK:
        return (b2s - w2s) - (b1 - w1)
    return (w2s - b2s) - (w1 - b1)


def endgame_move(board, color):
    """空点不多时，按官子价值排序，返回 (着法, 价值)。"""
    g = board.grid
    empties = [p for p in board.points if g[p] == EMPTY]
    if len(empties) > 50:
        return -1, 0.0
    cands = [p for p in empties
             if (not board.is_eye(p, color) and board.is_legal(color, p)
                 and not board.is_repetition(color, p))]
    if not cands:
        return -1, 0.0
    if len(cands) > 40:
        cands.sort(key=lambda p: big_value(board, p, color), reverse=True)
        cands = cands[:40]
    best, best_v = -1, -2.0
    for p in cands:
        v = territory_delta(board, color, p)
        if v is None:
            continue
        if v > best_v:
            best_v, best = v, p
    return best, best_v


# ----------------------------------------------------------------------
# 停手：该收手就收手
# ----------------------------------------------------------------------
def should_pass(board, color):
    """判定是否可以停一手。

    条件（全部满足才停）：
      * 已经过了布局阶段；
      * 双方没有只剩 2 气以内的棋块（还有得打就别停）；
      * 空点里没有面积大于 2 的"双方共有区"（还有大场/中腹可争就别停）。
    只贴一种颜色的空区是确定地，填了不增不减，不值得走。
    """
    g = board.grid
    if board.move_count < 2 * board.size:
        return False
    empties = [p for p in board.points if g[p] == EMPTY]
    if not empties:
        return True
    for _stones, libs, _c in _all_groups(board):
        if libs <= 2:
            return False
    seen = set()
    for p in empties:
        if p in seen:
            continue
        stack = [p]
        seen.add(p)
        region = []
        touch_b = touch_w = False
        while stack:
            q = stack.pop()
            region.append(q)
            for r in board.neighbors[q]:
                v = g[r]
                if v == EMPTY:
                    if r not in seen:
                        seen.add(r)
                        stack.append(r)
                elif v == BLACK:
                    touch_b = True
                elif v == WHITE:
                    touch_w = True
        if touch_b and touch_w and len(region) > 2:
            return False               # 还有中立大场
    return True


# ----------------------------------------------------------------------
# 对外接口
# ----------------------------------------------------------------------
def choose(board, color, engine_move, rank=None, last_opp=-1):
    """引擎着法 -> 最终着法。返回 (着法, 说明)。着法 -1 表示停一手。"""
    rank = rank or []
    move = engine_move

    # 1) 规则裁定：同形重复或非法着法，退到候选表里的下一手
    if move >= 0 and (not board.is_legal(color, move) or board.is_repetition(color, move)):
        move = -1
        for item in rank:
            mv = item[0]
            if mv >= 0 and board.is_legal(color, mv) and not board.is_repetition(color, mv):
                move = mv
                break
        if move < 0:
            return -1, "规则裁定：着法会造成同形重复，停一手"
        note_superko = "规则裁定：避开同形重复，改走候选下一手"
    else:
        note_superko = ""

    # 2) 局部战术：能提子 / 能打吃，一定走
    tm, info = aitactics.pressure_move(board, color, last_opp)
    if tm >= 0 and info.get("captured"):
        return tm, "局部战术：吃掉对方 %d 子" % info["captured"]
    if tm >= 0 and info.get("libs") == 1:
        return tm, "局部战术：打吃（对方只剩 1 气）"

    # 3) 停手判定
    if should_pass(board, color):
        return -1, "收官判断：无子可吃、无大场可占，停一手"

    # 4) 脱先：对方下小棋而引擎还贴着应
    if move >= 0 and is_small_move(board, color, last_opp):
        if _chebyshev(board, move, last_opp) <= 3:
            big = best_big_point(board, color)
            if big >= 0 and big != move and \
                    big_value(board, big, color) > big_value(board, move, color) + 8:
                return big, "脱先：对方下小棋，改占大场"

    # 5) 收官：按官子价值收最大的一手
    ep, ev = endgame_move(board, color)
    if ep >= 0 and (board.is_legal(color, ep) and
                    not board.is_repetition(color, ep)):
        if move < 0:
            return ep, "收官：收最大的官子"
        cur = territory_delta(board, color, move)
        if cur is None or ev > cur + 0.5:
            return ep, "收官：改收更大的官子"

    return move, note_superko
