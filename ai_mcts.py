# -*- coding: utf-8 -*-
"""ai_mcts.py —— 蒙特卡洛树搜索（MCTS + RAVE + 两气打吃启发）

参考实现思路（均出自公开论文）：
    * UCT / UCB1：Kocsis & Szepesvári (2006)、Browne et al. (2012) 综述；
    * RAVE / AMAF：Gelly & Silver (2007) "Combining Online and Offline Knowledge
      in UCT"，用"所有着法先试"的统计量给未充分访问的子结点提前估值，收敛更快；
    * 两气（two liberties）打吃启发：Cazenave (2009) "Playing the Right Atari"，
      模拟中对"只剩两气的棋块"做正确的打吃/救活，报告对 GnuGo 的胜率由 50% 升到 76%。

一次迭代四步：
    1. 选择：按 UCT+RAVE 的混合评分选子结点；
    2. 扩展：随机取一个未试过的着法；
    3. 模拟：用"提子 + 两气打吃 + 不自填眼"的启发式策略走到终局；
    4. 回传：同时更新访问次数/胜场与 AMAF 统计。
"""

import math
import random
import time

from goboard import BLACK, WHITE, EMPTY


class Node:
    __slots__ = ("move", "to_move", "parent", "children", "untried",
                 "visits", "wins", "amaf_v", "amaf_w", "prior")

    def __init__(self, move, to_move, parent, untried, prior=0.0):
        self.move = move
        self.to_move = to_move
        self.parent = parent
        self.children = []
        self.untried = untried
        self.visits = 0
        self.wins = 0.0
        self.amaf_v = {}      # 着法 -> AMAF 访问次数
        self.amaf_w = {}      # 着法 -> AMAF 胜场
        self.prior = prior    # 静态先验（大场/边角价值），弥补模拟次数不足时的全局判断


class MCTS:
    def __init__(self, color=BLACK, time_limit=3.0, c=1.0,
                 komi=7.5, seed=None, max_playout=None,
                 capture_rate=0.9, atari_rate=0.9, rave_b=0.02,
                 prior_c=1.0, local_rate=0.55):
        self.color = color
        self.time_limit = time_limit
        self.c = c
        self.komi = komi
        self.rng = random.Random(seed)
        self.max_playout = max_playout
        self.capture_rate = capture_rate
        self.atari_rate = atari_rate
        self.rave_b = rave_b
        self.prior_c = prior_c        # 先验在 UCT 评分里的权重
        self.local_rate = local_rate  # 模拟中"就近应"的比例，其余走全盘随机
        self._root_color = color    # 根节点视角（模拟估值按它的目差算）
        self.nodes_created = 0

    # ------------------------------------------------------------------
    def search(self, board):
        t0 = time.time()
        deadline = t0 + self.time_limit
        self.nodes_created = 0
        root_color = board.to_move
        self._root_color = root_color
        root = Node(None, root_color, None, self._candidates(board, strict=True))
        iterations = 0

        while iterations < 80000:
            if time.time() >= deadline and iterations >= 8:
                break
            iterations += 1

            node = root
            b = board.copy()
            path = [node]

            while not node.untried and node.children:
                node = self._uct_select(node)
                b.play(b.to_move, node.move)
                path.append(node)

            if node.untried and not b.finished:
                k = self.rng.randrange(len(node.untried))
                mv = node.untried.pop(k)
                ok, _ = b.play(b.to_move, mv)
                if not ok:
                    continue
                child = Node(mv, b.to_move, node, self._candidates(b),
                             prior=self._prior(b, mv))
                self.nodes_created += 1
                node.children.append(child)
                node = child
                path.append(node)

            winner, moves = self._playout(b, deadline)
            win = winner

            # 回传：普通统计
            n = node
            while n is not None:
                n.visits += 1
                n.wins += win
                n = n.parent

            # 回传：AMAF（只看靠上的几层，控制开销）
            for n in path[-6:]:
                av, aw = n.amaf_v, n.amaf_w
                for m in moves:
                    av[m] = av.get(m, 0) + 1
                    aw[m] = aw.get(m, 0) + win

        elapsed = time.time() - t0
        return self._summary(root, iterations, elapsed)

    # ------------------------------------------------------------------
    def _candidates(self, board, strict=False):
        """候选着法：去掉劫点与自己的眼，再做一次"接触点 + 大场"剪枝。

        原来一次要挂 360 多个子结点，19 路上一千次模拟摊到每个点上不到 3 次，
        统计全被噪声占满，一线路也显得"胜率高"。现在：
            * 贴着任何棋子的"接触点"全部保留（战斗都在这里发生）；
            * 空旷处的点按边角先验只留前 60 个（大场）。
        子结点从 360 降到 100 上下，同样的时间能把每个点算得更准。
        """
        g = board.grid
        ko = board.ko
        color = board.to_move
        contact = []
        wide = []
        for p in board.points:
            if g[p] != EMPTY or p == ko or board.is_eye(p, color):
                continue
            # 根节点直接面对真实棋局时必须过滤自杀和全局同形重复；
            # 树内轻量副本没有历史，只为速度保留 play() 的最终校验。
            if strict and (not board.is_legal(color, p) or
                           board.is_repetition(color, p)):
                continue
            nbs = board.neighbors[p]
            if g[nbs[0]] != EMPTY or g[nbs[1]] != EMPTY or \
                    g[nbs[2]] != EMPTY or g[nbs[3]] != EMPTY:
                contact.append(p)
            else:
                wide.append(p)
        if len(wide) > 60:
            wide.sort(key=lambda p: self._prior(board, p), reverse=True)
            del wide[60:]
        moves = contact + wide
        if board.passes >= 1:
            moves.append(-1)
        return moves

    def _score(self, node, ch):
        q = ch.wins / ch.visits if ch.visits else 0.5
        rv = node.amaf_v.get(ch.move, 0)
        if rv:
            rq = node.amaf_w.get(ch.move, 0) / rv
            beta = rv / (rv + ch.visits + 4.0 * rv * ch.visits * self.rave_b ** 2)
            q = (1 - beta) * q + beta * rq
        # 换到"当前该走棋的一方"的视角：本方取胜率，对方取 1-胜率，
        # 这样对手在树里是"尽力赢"的，而不是配合我方（原来那一版对手会帮我方）。
        if node.to_move != self._root_color:
            q = 1.0 - q
        # PUCT：先验决定"先试哪儿"，访问次数越多先验权重越低
        p = 0.5 + 0.5 * ch.prior
        if p < 0.01:
            p = 0.01
        elif p > 1.0:
            p = 1.0
        explore = self.prior_c * p * math.sqrt(node.visits + 1.0) / (1.0 + ch.visits)
        return q + explore

    # ------------------------------------------------------------------
    def _prior(self, board, p):
        """静态先验：一手棋在"大场/边角"上的天然价值（O(4)，可频繁调用）。

        19 路上纯靠模拟次数分不出四线与一线的差别，给个先验能让候选剪枝
        和树内选择都偏向空角大场，而不是贴着你上一手乱蹭。
        """
        if p < 0:
            return 0.0
        x, y = board.xy(p)
        s = board.size
        d = min(x - 1, s - x, y - 1, s - y)      # 离最近边线的格数
        if d == 0:
            v = -0.8                             # 一线
        elif d == 1:
            v = -0.1                             # 二线
        elif d == 2:
            v = 0.45                             # 三线
        elif d == 3:
            v = 0.50                             # 四线
        elif d == 4:
            v = 0.20
        else:
            v = 0.0
        if s >= 13:
            if x in (4, s - 3) and y in (4, s - 3):
                v += 0.90                        # 星位
            elif (x == s // 2 + 1 and y in (4, s - 3)) or \
                 (y == s // 2 + 1 and x in (4, s - 3)):
                v += 0.35                        # 边星
        near = 0
        for q in board.neighbors[p]:
            if board.grid[q] != EMPTY:
                near += 1
        v -= 0.05 * near                         # 上下左右已有子，价值略降
        return v

    def _uct_select(self, node):
        # 不再"见到没访问过的子结点就直接返回"——那样等于按生成顺序轮询，
        # 先验完全用不上；交给评分函数统一排序，未访问点靠探索项自然会轮到。
        best, best_val = None, -1e18
        for ch in node.children:
            val = self._score(node, ch)
            if val > best_val:
                best_val, best = val, ch
        return best

    # ------------------------------------------------------------------
    def _playout(self, board, deadline=None):
        """启发式模拟到终局（或截断），返回 (根方视角的 0~1 分值, 着法序列)。"""
        g = board.grid
        rng = self.rng
        empties = [p for p in board.points if g[p] == EMPTY]
        color = board.to_move
        passes = 0
        moves = 0
        seq = []
        # 19 路一盘三百多手，模拟被截断在 260 手会让终局数子失真，按棋盘大小放宽
        # 19 路一盘要三四百手，模拟跑到底太贵；跑到这个手数就用地盘估值收尾
        if board.size >= 13:
            limit = self.max_playout or 160
        else:
            limit = self.max_playout or int(board.size * board.size * 1.2)

        if board.finished:
            return self._position_value(board), []

        while passes < 6 and moves < limit and not board.finished:
            # 19 路模拟很慢，必须比外层更频繁地看表，否则一手会拖到几十秒
            if deadline is not None and (moves & 31) == 0 and time.time() > deadline:
                break
            played = False

            # ① 提子：对方只剩一气的块，直接提掉
            if rng.random() < self.capture_rate:
                cap = self._capture_point(board, color)
                if cap is not None:
                    ok, _cap_count = board.play(color, cap)
                    if ok:
                        if cap in empties:
                            empties.remove(cap)
                        # 被提掉的位置重新变成空点，后续模拟仍可使用。
                        for s in board.history[-1]["captured"]:
                            if s not in empties:
                                empties.append(s)
                        seq.append(cap)
                        played = True

            # ② 两气打吃 / 两气救活
            if not played and rng.random() < self.atari_rate:
                mv = self._two_liberty_move(board, color)
                if mv is not None:
                    ok, _cap_count = board.play(color, mv)
                    if ok:
                        if mv in empties:
                            empties.remove(mv)
                        for s in board.history[-1]["captured"]:
                            if s not in empties:
                                empties.append(s)
                        seq.append(mv)
                        played = True

            # ③ 随机落子（不填自己的眼）
            n = 0 if played else len(empties)
            if not played and n:
                # 模拟不要一味全盘乱撒：对方刚下过的地方多半还在打，先就近应，
                # 一定比例再走全盘，兼顾局部接触战与全局大场。
                last = board.last_move
                want_local = last >= 0 and rng.random() < self.local_rate
                if want_local:
                    lx, ly = board.xy(last)
                tries = n if n < 16 else 16
                while tries > 0:
                    k = rng.randrange(len(empties))
                    mv = empties[k]
                    if want_local:
                        mx, my = board.xy(mv)
                        if abs(mx - lx) > 3 or abs(my - ly) > 3:
                            tries -= 1
                            continue
                    if board.is_eye(mv, color):
                        tries -= 1
                        continue
                    ok, _ = board.play(color, mv)   # 直接落子，非法再换一点（省一次求气）
                    if not ok:
                        tries -= 1
                        continue
                    empties[k] = empties[-1]
                    empties.pop()
                    seq.append(mv)
                    played = True
                    break
                if not played:
                    for idx in range(len(empties) - 1, -1, -1):
                        mv = empties[idx]
                        if board.is_eye(mv, color):
                            continue
                        ok, _ = board.play(color, mv)
                        if not ok:
                            continue
                        empties[idx] = empties[-1]
                        empties.pop()
                        seq.append(mv)
                        played = True
                        break

            if not played:
                board.play(color, -1)
                seq.append(-1)
                passes += 1
            else:
                passes = 0
            color = WHITE if color == BLACK else BLACK
            moves += 1

        return self._position_value(board), seq

    def _position_value(self, board):
        """按当前数子结果返回根方视角的 0~1 估值。"""
        b_score, w_score = board.score()
        w_score += self.komi
        # 用目差而不是胜负：19 路模拟常被截断，直接判胜负会被贴目压成常量。
        if self._root_color == BLACK:
            margin = b_score - w_score
        else:
            margin = w_score - b_score
        return 1.0 / (1.0 + math.exp(-max(-400.0, min(400.0, margin)) / 8.0))

    # ------------------------------------------------------------------
    def _capture_point(self, board, color):
        """对方只剩一气的块 -> 它唯一那口气。"""
        last = board.last_move
        if last < 0:
            return None
        g = board.grid
        opp = WHITE if color == BLACK else BLACK
        seeds = []
        if g[last] == opp:
            seeds.append(last)
        seeds.extend(q for q in board.neighbors[last] if g[q] == opp)
        seen = set()
        for seed in seeds:
            if seed in seen:
                continue
            stones, libs = board.group(seed)
            seen.update(stones)
            if libs != 1:
                continue
            for s in stones:
                for r in board.neighbors[s]:
                    if g[r] == EMPTY:
                        return r
        return None

    def _two_liberty_move(self, board, color):
        """两气处理：先救自己两气的块，再打吃对方两气的块。

        与 Cazenave (2009) 的结论一致：二气棋块是模拟里最容易出错的地方，
        对它做"正确的打吃/连接"能让模拟结果显著贴近真实对杀。
        """
        last = board.last_move
        if last < 0:
            return None
        g = board.grid
        opp = WHITE if color == BLACK else BLACK

        def libs_of(stones):
            out = []
            for s in stones:
                for r in board.neighbors[s]:
                    if g[r] == EMPTY and r not in out:
                        out.append(r)
            return out

        # 先救自己：贴上一手的两气己方块（下在其一口气上）
        for q in board.neighbors[last]:
            if g[q] != color:
                continue
            stones, libs = board.group(q)
            if libs != 2:
                continue
            for r in libs_of(stones):
                if not board.is_eye(r, color) and board.is_legal(color, r):
                    return r

        # 再打吃：贴上一手的两气对方块。两气的块，下在其任意一口气上都必然变成一口气
        for q in board.neighbors[last]:
            if g[q] != opp:
                continue
            stones, libs = board.group(q)
            if libs != 2:
                continue
            for r in libs_of(stones):
                if board.is_legal(color, r):
                    return r
        return None

    # ------------------------------------------------------------------
    def _summary(self, root, iterations, elapsed):
        if not root.children:
            return {"move": -1, "winrate": 0.5, "visits": 0, "nodes": 0,
                    "elapsed": elapsed, "simulations": iterations, "rank": []}
        ranked = sorted(root.children,
                        key=lambda n: (n.visits, n.wins / n.visits if n.visits else 0),
                        reverse=True)
        top = ranked[:3]
        limit = top[0].visits * 0.6
        best = max([n for n in top if n.visits >= limit] or top,
                   key=lambda n: n.wins / n.visits if n.visits else 0.0)
        rank = [(ch.move, ch.visits, ch.wins / ch.visits if ch.visits else 0.0)
                for ch in ranked[:5]]
        return {
            "move": best.move,
            "winrate": best.wins / best.visits if best.visits else 0.0,
            "visits": best.visits,
            "nodes": self.nodes_created,
            "elapsed": elapsed,
            "simulations": iterations,
            "rank": rank,
        }
