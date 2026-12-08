# -*- coding: utf-8 -*-
"""局部战术层：贴身紧气 / 围吃。

搜索引擎（α-β 或 MCTS）擅长全局取舍，但在弱棋盘上容易"跑远"。
本模块在引擎给出着法之后做一次局部校验：

* 对方刚下的一手如果只剩 1~3 气，就在它周围找一手能继续紧气（甚至提掉）的点；
* 如果引擎跑到很远的地方，而对方这块棋已经很危险，就用局部紧气着法覆盖引擎着法。

这样 AI 的行为符合初学者的直觉——它确实在"围你的子、吃你的子"，
同时又保留了引擎在全局上的判断。
"""

BLACK, WHITE, EMPTY, WALL = 1, 2, 0, 3


def _manhattan(a, b, W):
    ax, ay = a % W, a // W
    bx, by = b % W, b // W
    return abs(ax - bx) + abs(ay - by)


def _is_own_eye(board, color, p):
    """p 是不是自己的眼（四邻全是自己的子），不往自己眼里填。"""
    for q in board.neighbors[p]:
        if board.grid[q] != color:
            return False
    return True


def _libs_of_group(board, pos):
    stones, _ = board.group(pos)
    return stones, board._libs_of(stones)


def pressure_move(board, color, last_opp=-1, radius=2):
    """在对方上一手附近找一手紧气/围吃着法。

    返回 (着法, 信息字典)；没有合适的着法时着法为 -1。
    信息字典：libs（走后对方这块棋剩下的气）、captured（提子数）、dist（离对方上一手的距离）
    """
    g = board.grid
    opp = WHITE if color == BLACK else BLACK
    if last_opp < 0 or g[last_opp] != opp:
        return -1, {}

    stones, _ = board.group(last_opp)
    if len(stones) == 0:
        return -1, {}

    # 目标棋块：对方上一手所在的整块棋
    own_libs = board._libs_of(stones)
    if not own_libs:
        return -1, {}

    # 候选点：目标棋块的气 + 周围 radius 内的空点里贴着对方子的点
    cand = set(own_libs)
    for s in stones:
        for q in board.neighbors[s]:
            if g[q] == EMPTY:
                cand.add(q)
        # 扩一圈，用于"围"而不是只"紧气"
        for q in board.neighbors[s]:
            for r in board.neighbors[q]:
                if g[r] == EMPTY and _manhattan(r, last_opp, board.W) <= radius + 1:
                    cand.add(r)

    best = -1
    best_score = -1e9
    best_info = {}

    for p in sorted(cand):
        if board.is_repetition(color, p):
            continue
        if not board.is_legal(color, p):
            continue
        if _is_own_eye(board, color, p):
            continue

        # 模拟这一手
        b2 = board.copy()
        ok, cap = b2.play(color, p)
        if not ok:
            continue
        libs = 0
        if b2.grid[last_opp] == opp:
            _, lib_list = _libs_of_group(b2, last_opp)
            libs = len(lib_list)
        else:
            libs = 0                      # 直接提掉

        # 打分：提子最高，其次把这块棋打成 1 气、2 气
        score = 0.0
        if cap:
            score += 400 + 40 * cap
        if libs == 0:
            score += 300
        elif libs == 1:
            score += 260
        elif libs == 2:
            score += 150
        elif libs == 3:
            score += 60

        # 贴着对方子下（相邻对方子越多越像"围"）
        adj_opp = sum(1 for q in b2.neighbors[p] if board.grid[q] == opp)
        score += 18 * adj_opp
        # 自己的子接应
        adj_own = sum(1 for q in b2.neighbors[p] if board.grid[q] == color)
        score += 8 * adj_own
        # 不往边上退
        x, y = board.xy(p)
        if 1 < x < board.size and 1 < y < board.size:
            score += 4

        if score > best_score:
            best_score = score
            best = p
            best_info = {"libs": libs, "captured": cap,
                         "dist": _manhattan(p, last_opp, board.W),
                         "score": score}

    return best, best_info


def choose(board, color, engine_move, last_opp=-1):
    """把引擎着法和局部战术结合，返回最终着法。

    覆盖规则（保守，只在明显该贴身时覆盖）：
    1. 能提子 / 能把对方打成 1 气 —— 一定要走；
    2. 引擎跑到 4 格以外，而对方这块棋只剩 2~3 气 —— 改走局部紧气；
    3. 其余情况尊重引擎。
    """
    move, info = pressure_move(board, color, last_opp)
    if move < 0:
        return engine_move, ""

    if info.get("captured"):
        return move, "局部战术：吃掉对方 %d 子" % info["captured"]
    if info.get("libs") == 1:
        return move, "局部战术：把对方打成 1 气（打吃）"
    if info.get("libs") is not None and info.get("libs") <= 3 and (
            engine_move < 0 or _manhattan(engine_move, last_opp, board.W) >= 4):
        return move, "局部战术：继续紧气（对方剩 2 气）"
    if engine_move < 0 and info.get("score", 0) >= 100:
        return move, "局部战术：不收手，继续攻这块棋"
    return engine_move, ""
