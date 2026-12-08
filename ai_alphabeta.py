# -*- coding: utf-8 -*-
"""ai_alphabeta.py —— 极大极小搜索 + α-β 剪枝（含静止搜索）

结构：
    1. 负极大值（negamax）递归，α-β 剪枝；
    2. 迭代加深 2→6 层，超过时间上限就返回上一层的结果；
    3. 着法生成先做一次"棋块分析"（一次扫描算出每块的大小与气），
       再据此打分排序、限制宽度；
    4. 叶结点做"静止搜索"（quiescence）：只要还提得动子就继续算，
       避免在深度边界漏看提子，这是棋力提升最明显的一处。

评估函数（相对轮走方）：
    棋块价值 = 子数 + 气数（气越少越危险，一气重罚）
             + 位置分 + 提子差 + 眼位/实地奖励
"""

import math
import time

from goboard import BLACK, WHITE, EMPTY

ENGINE_VERSION = "v7 超级劫＋裁判层"


def _sigmoid(v):
    """把分值映射到 0~1，做上下限保护，避免 exp 溢出。"""
    v = max(-400.0, min(400.0, v / 40.0))
    return 1.0 / (1.0 + math.exp(-v))


class AlphaBeta:
    def __init__(self, color=BLACK, depth=6, width=12, time_limit=3.0,
                 komi=7.5, seed=None, quiescence=3):
        self.color = color
        self.max_depth = depth
        self.width = width
        self.time_limit = time_limit
        self.komi = komi
        self.seed = seed
        self.qdepth = quiescence
        self.deadline = 0.0
        self.nodes = 0

    # ------------------------------------------------------------------
    # 位置分：三四线价值高，一路、二路低
    _POS = [2.0, 4.0, 8.5, 9.0, 7.0, 6.0, 5.0, 4.0, 3.0, 3.0]

    def _pos(self, board, p):
        x, y = board.xy(p)
        s = board.size
        d = min(x - 1, s - x, y - 1, s - y)
        return self._POS[d] if d < len(self._POS) else 3.0

    # ------------------------------------------------------------------
    def search(self, board):
        t0 = time.time()
        self.deadline = t0 + self.time_limit
        self.nodes = 0
        best_move, best_val, reached = -1, 0.0, 0
        scores = {}
        prev = {}

        for depth in range(2, self.max_depth + 1):
            try:
                mv, val, partial = self._root_search(board, depth, prev)
            except TimeoutError:
                break
            if mv is not None:
                best_move, best_val, reached = mv, val, depth
                scores = partial
                prev = partial
            if time.time() - t0 > self.time_limit * 0.55:
                break

        if best_move is None:                 # 时间太紧，退化为一步贪心
            best_move = self._greedy(board)

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:5]
        winrate = _sigmoid(best_val)
        return {
            "move": best_move,
            "winrate": winrate,
            "visits": self.nodes,
            "nodes": self.nodes,
            "elapsed": time.time() - t0,
            "simulations": self.nodes,
            "depth": reached,
            "rank": [(m, 0, _sigmoid(v)) for m, v in ranked],
            "score": best_val,
        }

    def _root_search(self, board, depth, prev=None):
        color = board.to_move
        moves = self._gen_moves(board, self.width * 2)
        moves = [m for m in moves if m == -1 or
                 (board.is_legal(color, m) and
                  not board.is_repetition(color, m))]
        if not moves:
            return -1, 0.0, {}
        if prev:                               # 用上一层的最佳着法排前面，剪枝更有效
            moves.sort(key=lambda m: -prev.get(m, -1e18))
        alpha, beta = -1e9, 1e9
        best_move, best_val = None, -1e9
        scores = {}
        for mv in moves:
            child = board.copy()
            ok, _ = child.play(color, mv)
            if not ok:
                continue
            val = -self._negamax(child, depth - 1, -beta, -alpha, 1)
            scores[mv] = val
            if val > best_val:
                best_val, best_move = val, mv
            if val > alpha:
                alpha = val
        return best_move, best_val, scores

    # ------------------------------------------------------------------
    def _negamax(self, board, depth, alpha, beta, ply):
        self.nodes += 1
        if (self.nodes & 63) == 0 and time.time() > self.deadline:
            raise TimeoutError

        if board.finished:
            b, w = board.score()
            w += self.komi
            diff = (b - w) if board.to_move == BLACK else (w - b)
            return diff * 30.0
        if depth <= 0:
            return self._quiesce(board, alpha, beta, self.qdepth)

        moves = self._gen_moves(board, self.width)
        if not moves:
            return self._evaluate(board)

        best = -1e9
        me = board.to_move
        first = True
        for mv in moves:
            child = board.copy()
            ok, _ = child.play(me, mv)
            if not ok:
                continue
            if first:                          # 主变例搜索（PVS）：第一手全窗口
                val = -self._negamax(child, depth - 1, -beta, -alpha, ply + 1)
                first = False
            else:                              # 其余先用零窗口试探，试探失败再全窗口重算
                val = -self._negamax(child, depth - 1, -alpha - 1, -alpha, ply + 1)
                if alpha < val < beta:
                    val = -self._negamax(child, depth - 1, -beta, -alpha, ply + 1)
            if val > best:
                best = val
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break                      # α-β 剪枝
        return best

    def _quiesce(self, board, alpha, beta, qdepth):
        """静止搜索：只展开"提子/逃子"这类会剧烈改变局面的着法。"""
        stand = self._evaluate(board)
        if qdepth <= 0:
            return stand
        if stand >= beta:
            return stand
        if stand > alpha:
            alpha = stand

        moves = self._forcible_moves(board, 6)
        if not moves:
            return stand

        best = stand
        me = board.to_move
        for mv in moves:
            child = board.copy()
            ok, _ = child.play(me, mv)
            if not ok:
                continue
            val = -self._quiesce(child, -beta, -alpha, qdepth - 1)
            if val > best:
                best = val
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break
        return best

    def _forcible_moves(self, board, limit):
        """只挑"能提子"和"能救自己被打吃的棋块"的点。"""
        g = board.grid
        color = board.to_move
        opp = WHITE if color == BLACK else BLACK
        info, _ = self._analyze(board)
        ko = board.ko
        out = []
        for p in board.points:
            if g[p] != EMPTY or p == ko:
                continue
            cap = 0
            rescue = 0
            for q in board.neighbors[p]:
                v = g[q]
                if v == opp:
                    sz, lb = info[q]
                    if lb == 1:
                        cap += sz
                elif v == color:
                    sz, lb = info[q]
                    if lb == 1:
                        rescue += sz
            if cap:
                out.append((cap * 10.0, p))
            elif rescue:
                out.append((rescue * 8.0, p))
        out.sort(reverse=True)
        return [p for _, p in out[:limit]]

    # ------------------------------------------------------------------
    def _analyze(self, board):
        """一次扫描算出所有棋块：返回 (info[点]=(子数, 气数), 棋块列表)。"""
        g = board.grid
        info = {}
        groups = []
        seen = bytearray(len(g))
        for p in board.points:
            if g[p] == EMPTY or seen[p]:
                continue
            stones, libs = board.group(p)
            rec = (len(stones), libs)
            for s in stones:
                seen[s] = 1
                info[s] = rec
            groups.append((g[p], stones, len(stones), libs))
        return info, groups

    def _evaluate(self, board):
        """局面评估，返回值相对 board.to_move。"""
        g = board.grid
        me = board.to_move
        opp = WHITE if me == BLACK else BLACK
        _, groups = self._analyze(board)
        score = 0.0
        pos = self._pos
        for color, stones, sz, libs in groups:
            val = sz * 10.0 + min(libs, 6) * 1.8
            # 气越少越危险：按块的大小放大惩罚，逼着引擎去紧对方的气、也保住自己的气
            k = min(sz, 5)
            if libs == 1:
                val -= 14.0 + 4.0 * k
            elif libs == 2:
                val -= 2.0 + 2.2 * k
            elif libs == 3:
                val -= 0.8 * k
            elif libs == 4:
                val -= 0.4 * k
            val += sum(pos(board, s) for s in stones) * 0.22
            score += val if color == me else -val

        # 眼位与实地：四周都是同一方的空点，基本就是该方的眼或地
        for p in board.points:
            if g[p] != EMPTY:
                continue
            nb = board.neighbors[p]
            c = g[nb[0]]
            if c == EMPTY or c == 3:
                continue
            if g[nb[1]] == c and g[nb[2]] == c and g[nb[3]] == c:
                score += 2.0 if c == me else -2.0

        score += (board.captures[me] - board.captures[opp]) * 9.0
        return score

    # ------------------------------------------------------------------
    def _gen_moves(self, board, width):
        """生成候选着法并按启发式排序（宽度受限）。"""
        g = board.grid
        color = board.to_move
        opp = WHITE if color == BLACK else BLACK
        last = board.last_move
        lx = ly = -99
        if last >= 0:
            lx, ly = board.xy(last)
        info, _ = self._analyze(board)
        ko = board.ko
        cands = []
        for p in board.points:
            if (g[p] != EMPTY or p == ko or
                    board.is_repetition(color, p)):
                continue
            s = self._pos(board, p) * 0.6
            cap = atari = rescue = empties = 0
            touch = 0
            press = 0.0
            libs_after = 0
            for q in board.neighbors[p]:
                v = g[q]
                if v == opp:
                    touch += 1
                    sz, lb = info[q]
                    if lb == 1:
                        cap += sz
                    elif lb == 2:
                        atari += 1
                        press += 60.0 + 8.0 * min(sz, 5)   # 打吃对方：围杀的第一步
                    elif lb == 3:
                        press += 26.0 + 3.5 * min(sz, 5)    # 收紧三气的块
                    elif lb == 4:
                        press += 12.0 + 1.6 * min(sz, 5)    # 四气也要靠上去封头
                elif v == color:
                    sz, lb = info[q]
                    if lb == 1:
                        rescue += sz
                    elif lb == 2:
                        s += 3.0
                    libs_after += lb - 1
                else:
                    empties += 1
            libs_after += empties
            if cap == 0 and libs_after == 0:
                continue                       # 自杀（近似判定，精确判定交给 play）
            s += cap * 45.0
            s += atari * 12.0 + press
            s += touch * 20.0                  # 贴着对方的棋子下，不脱先在原地做空
            if rescue:
                s += 45.0 + rescue * 6.0        # 救出被打吃的己方块
            if libs_after == 1 and cap == 0:
                s -= 32.0                       # 自己送成打吃
            else:
                s += min(libs_after, 4) * 2.0
            if board.is_eye(p, color):
                s -= 90.0
            if last >= 0:
                x, y = board.xy(p)
                dist = max(abs(x - lx), abs(y - ly))
                if dist <= 1:
                    s += 4.0                       # 稍微照顾上一手附近，但不许整局困在一角
                elif dist == 2:
                    s += 1.0
            cands.append((s, p))
        cands.sort(reverse=True)
        moves = [p for _, p in cands[:width]]
        # 对手已经停一手时，把"停一手（终局）"也作为候选，交给搜索判断
        if board.passes >= 1:
            moves.append(-1)
        return moves

    def _greedy(self, board):
        moves = self._gen_moves(board, 1)
        return moves[0] if moves else -1
