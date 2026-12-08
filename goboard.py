# -*- coding: utf-8 -*-
"""goboard.py —— 围棋规则引擎

棋盘采用"带围墙的一维数组"表示：
    +-------------------------+
    | 3 3 3 ... 3 |           |   3 = WALL（围墙，占位，避免边界判断）
    | 3 . . . . . |           |   0 = EMPTY（空点）
    | 3 . X O . . |           |   1 = BLACK（黑子）
    | ...                     |   2 = WHITE（白子）
    +-------------------------+
索引 idx = y * W + x，其中 W = size + 2，x、y 均取 1..size。

实现规则（中国规则 / Tromp-Taylor 风格）：
    1. 气：棋子沿上下左右相连的同色棋块，其相邻空点数即"气"；
    2. 提子：落子后对方棋块气为 0 时整体提掉；
    3. 禁着点：落子后己方棋块无气（且未提对方子）为自杀，禁止；
    4. 劫争：立即回提由简单劫（ko）禁着点禁止；整盘同形重复由超级劫
       （positional superko）禁止，三劫循环、循环劫、长生劫都在此列；
    5. 停一手（pass）：双方各连续停一手三次即终局；
    6. 数子：中国规则数子法，子 + 空（单官/围空），白方加贴目；
    7. 终局判死：两眼为活，单眼按大眼气数表判（直三、曲三、丁四、方四、
       刀把五、花五为死，直四、曲四、直五、板六为活），双活不算死。
"""

import random

BLACK, WHITE, EMPTY, WALL = 1, 2, 0, 3
COLOR_NAME = {BLACK: "黑", WHITE: "白", EMPTY: "空"}

_ZOBRIST_CACHE = {}


def _zobrist(size):
    """每个 (点, 颜色) 一个 62 位随机数，用于整盘局面的增量哈希。

    随机种子写死，保证同一棋盘每次运行得到的哈希一致（复现测试用）。
    """
    tab = _ZOBRIST_CACHE.get(size)
    if tab is None:
        rnd = random.Random(24011925 + size)
        n = (size + 2) * (size + 2)
        tab = [[0, rnd.getrandbits(62), rnd.getrandbits(62)] for _ in range(n)]
        _ZOBRIST_CACHE[size] = tab
    return tab


class Board:
    """围棋棋盘与规则引擎。"""

    def __init__(self, size=9, komi=7.5):
        if not 5 <= size <= 25:
            raise ValueError("棋盘大小应在 5~25 之间")
        self.size = size
        self.komi = komi
        self.W = size + 2
        n = self.W * self.W
        self.grid = bytearray([WALL]) * n
        for y in range(1, size + 1):
            base = y * self.W
            for x in range(1, size + 1):
                self.grid[base + x] = EMPTY

        self._build_tables()
        self._mark = [0] * n          # 棋块访问标记（用时间戳区分，免清零）
        self._libmark = [0] * n       # 气访问标记
        self._stamp = 1

        self.ko = -1                  # 劫争禁着点
        self.to_move = BLACK
        self.captures = {BLACK: 0, WHITE: 0}   # 各方提掉的对方子数
        self.history = []             # 落子历史，用于悔棋 / 棋谱
        self.move_count = 0
        self.passes = 0               # 连续停一手次数（双方合计）
        self.pass_b = 0               # 黑方连续停一手次数
        self.pass_w = 0               # 白方连续停一手次数
        self.last_move = -1

        # 超级劫：整盘同形禁着
        self.superko = True
        self.zob = _zobrist(size)
        self.hash = 0                 # 当前局面哈希（只由棋子分布决定）
        self.pos_history = {0}        # 出现过的所有局面哈希（空盘 = 0）

    # ------------------------------------------------------------------
    # 基础工具
    # ------------------------------------------------------------------
    def _build_tables(self):
        W = self.W
        n = W * W
        self.neighbors = [()] * n
        self.diagonals = [()] * n
        self.points = []
        for y in range(1, self.size + 1):
            for x in range(1, self.size + 1):
                i = y * W + x
                self.points.append(i)
                self.neighbors[i] = (i - 1, i + 1, i - W, i + W)
                self.diagonals[i] = (i - W - 1, i - W + 1, i + W - 1, i + W + 1)

    def idx(self, x, y):
        """(列, 行) -> 一维索引，x、y 从 1 开始。"""
        return y * self.W + x

    def xy(self, pos):
        """一维索引 -> (列, 行)。"""
        return pos % self.W, pos // self.W

    def copy(self, keep_history=False):
        """复制一个棋盘。

        搜索树用默认的轻量副本（不带历史，也不做超级劫）；
        交给外部引擎或需要重放棋谱的地方传 keep_history=True，
        否则 KataGo 只会看到空棋盘。
        """
        b = Board.__new__(Board)
        b.size = self.size
        b.W = self.W
        b.komi = self.komi
        b.grid = bytearray(self.grid)
        b.neighbors = self.neighbors
        b.diagonals = self.diagonals
        b.points = self.points
        b._mark = [0] * len(self.grid)
        b._libmark = [0] * len(self.grid)
        b._stamp = 1
        b.ko = self.ko
        b.to_move = self.to_move
        b.captures = dict(self.captures)
        b.history = [dict(rec) for rec in self.history] if keep_history else []
        b.move_count = self.move_count
        b.passes = self.passes
        b.pass_b = self.pass_b
        b.pass_w = self.pass_w
        b.last_move = self.last_move
        # 搜索副本不做超级劫判定（没有历史局面，也为了速度）；
        # 保留历史的副本要继续判同形重复。
        b.superko = self.superko if keep_history else False
        b.zob = self.zob
        b.hash = self.hash
        b.pos_history = set(self.pos_history) if keep_history else set()
        return b

    # ------------------------------------------------------------------
    # 棋块与气
    # ------------------------------------------------------------------
    def group(self, pos):
        """返回 (该棋块所有点列表, 气数)。"""
        g = self.grid
        color = g[pos]
        st = self._stamp
        self._stamp += 2
        m, lm = self._mark, self._libmark
        m[pos] = st
        stack = [pos]
        stones = []
        libs = 0
        while stack:
            p = stack.pop()
            stones.append(p)
            for q in self.neighbors[p]:
                v = g[q]
                if v == EMPTY:
                    if lm[q] != st:
                        lm[q] = st
                        libs += 1
                elif v == color and m[q] != st:
                    m[q] = st
                    stack.append(q)
        return stones, libs

    def _own_liberties_after(self, color, pos):
        """假设 color 在空点 pos 落子后，己方棋块的气数（不考虑提子）。"""
        g = self.grid
        st = self._stamp
        self._stamp += 2
        m, lm = self._mark, self._libmark
        libs = 0
        for q in self.neighbors[pos]:
            if g[q] == EMPTY and lm[q] != st:
                lm[q] = st
                libs += 1
        for q in self.neighbors[pos]:
            if g[q] == color and m[q] != st:
                m[q] = st
                stack = [q]
                while stack:
                    p = stack.pop()
                    for r in self.neighbors[p]:
                        v = g[r]
                        if v == EMPTY:
                            if r != pos and lm[r] != st:
                                lm[r] = st
                                libs += 1
                        elif v == color and m[r] != st:
                            m[r] = st
                            stack.append(r)
        return libs

    # ------------------------------------------------------------------
    # 合法性 / 落子 / 悔棋
    # ------------------------------------------------------------------
    def is_legal(self, color, pos):
        """判断 color 在 pos 落子是否合法；pos = -1 表示停一手（总是合法）。"""
        if pos == -1:
            return True
        if pos < 0 or pos >= len(self.grid):
            return False
        g = self.grid
        if g[pos] != EMPTY:
            return False
        if pos == self.ko:
            return False
        opp = WHITE if color == BLACK else BLACK
        for q in self.neighbors[pos]:
            if g[q] == opp and self.group(q)[1] == 1:
                return True                      # 能提子，必合法
        return self._own_liberties_after(color, pos) > 0

    def is_repetition(self, color, pos):
        """在 pos 落子后是否会让整盘局面与之前某一手完全相同（超级劫禁着）。

        判的是"位置超级劫"：只要棋子分布相同就禁，不看轮到谁走。
        三劫循环、循环劫、长生劫这类反复提来提去的局面都靠这一条拦住。
        """
        if pos == -1 or not self.superko:
            return False
        if pos < 0 or pos >= len(self.grid):
            return False
        g = self.grid
        if g[pos] != EMPTY:
            return False
        opp = WHITE if color == BLACK else BLACK
        h = self.hash ^ self.zob[pos][color]
        captured = set()
        g[pos] = color
        for q in self.neighbors[pos]:
            if g[q] == opp:
                stones, libs = self.group(q)
                if libs == 0:
                    captured.update(stones)
        for s in captured:
            g[s] = EMPTY
            h ^= self.zob[s][opp]
        legal = bool(captured) or self._own_liberties_after(color, pos) > 0
        for s in captured:
            g[s] = opp
        g[pos] = EMPTY
        if not legal:
            return False
        return h in self.pos_history

    def play(self, color, pos):
        """落子，返回 (是否成功, 提子数)。pos = -1 表示停一手。"""
        if pos == -1:
            self.history.append({
                "color": color, "pos": -1, "captured": [],
                "ko": self.ko, "passes": self.passes, "last_move": self.last_move,
                "move_count": self.move_count, "cap": self.captures[color],
                "to_move": self.to_move,
                "pass_b": self.pass_b, "pass_w": self.pass_w,
                "hash_old": self.hash,
            })
            self.passes += 1
            if color == BLACK:
                self.pass_b += 1
            else:
                self.pass_w += 1
            self.ko = -1
            self.last_move = -1
            self.move_count += 1
            self.to_move = WHITE if color == BLACK else BLACK
            return True, 0

        if not self.is_legal(color, pos):
            return False, 0

        g = self.grid
        opp = WHITE if color == BLACK else BLACK
        captured = set()
        g[pos] = color
        for q in self.neighbors[pos]:
            if g[q] == opp:
                stones, libs = self.group(q)
                if libs == 0:
                    captured.update(stones)
        captured = sorted(captured)
        for s in captured:
            g[s] = EMPTY
        if not captured and self._own_liberties_after(color, pos) == 0:
            g[pos] = EMPTY                       # 自杀，恢复（正常情况下已被拦截）
            return False, 0

        # 超级劫：整盘同形重复（三劫循环、循环劫、长生劫）一律禁着
        new_hash = self.hash ^ self.zob[pos][color]
        for s in captured:
            new_hash ^= self.zob[s][opp]
        if self.superko and new_hash in self.pos_history:
            g[pos] = EMPTY
            for s in captured:
                g[s] = opp
            return False, 0

        # 简单劫：单子提单子，且提子后己方也是单子一气
        new_ko = -1
        if len(captured) == 1:
            stones, libs = self.group(pos)
            if len(stones) == 1 and libs == 1:
                new_ko = captured[0]

        self.history.append({
            "color": color, "pos": pos, "captured": captured,
            "ko": self.ko, "passes": self.passes, "last_move": self.last_move,
            "move_count": self.move_count, "cap": self.captures[color],
            "to_move": self.to_move,
            "pass_b": self.pass_b, "pass_w": self.pass_w,
            "hash_old": self.hash,
        })
        self.captures[color] += len(captured)
        self.hash = new_hash
        self.pos_history.add(new_hash)
        self.ko = new_ko
        self.passes = 0
        self.pass_b = 0
        self.pass_w = 0
        self.last_move = pos
        self.move_count += 1
        self.to_move = opp
        return True, len(captured)

    def undo(self):
        """悔一手。"""
        if not self.history:
            return False
        rec = self.history.pop()
        self.ko = rec["ko"]
        self.passes = rec["passes"]
        self.pass_b = rec.get("pass_b", 0)
        self.pass_w = rec.get("pass_w", 0)
        self.last_move = rec["last_move"]
        self.move_count = rec["move_count"]
        self.to_move = rec["color"]
        self.captures[rec["color"]] = rec["cap"]
        if rec["pos"] != -1:
            self.grid[rec["pos"]] = EMPTY
            back = WHITE if rec["color"] == BLACK else BLACK
            for s in rec["captured"]:
                self.grid[s] = back
            # 悔棋要把这一手造成的局面从"出现过"里撤掉
            if self.superko and self.hash in self.pos_history:
                self.pos_history.discard(self.hash)
            self.hash = rec.get("hash_old", self.hash)
        return True

    # ------------------------------------------------------------------
    # 着法生成 / 终局判断
    # ------------------------------------------------------------------
    def legal_moves(self, color):
        """返回所有合法落子点（不含停一手）。"""
        g = self.grid
        return [p for p in self.points if g[p] == EMPTY and self.is_legal(color, p)]

    def is_eye(self, pos, color):
        """判断空点是否为自己的"眼"（四邻皆己方子，且至少三个对角为己方或边界）。

        随机对局中用于避免自填眼位，可显著提高模拟质量。
        """
        g = self.grid
        for q in self.neighbors[pos]:
            if g[q] != color:
                return False
        own = total = 0
        for q in self.diagonals[pos]:
            v = g[q]
            if v == WALL:
                continue
            total += 1
            if v == color:
                own += 1
        if total < 4:            # 角、边上：要求可用对角全为已方
            return own == total
        return own >= 3

    def score(self, dead=None):
        """中国规则数子法：返回 (黑方占地, 白方占地)，不含贴目。

        dead 为判死的点集合：死子不计入本方，其空出的点按对方的空计。
        """
        g = self.grid
        W = self.W
        dead = dead or ()
        seen = bytearray(len(g))
        black = white = 0
        for y in range(1, self.size + 1):
            for x in range(1, self.size + 1):
                p = y * W + x
                v = EMPTY if p in dead else g[p]
                if v == BLACK:
                    black += 1
                elif v == WHITE:
                    white += 1
                elif not seen[p]:
                    seen[p] = 1
                    stack = [p]
                    region = []
                    touch_b = touch_w = False
                    while stack:
                        q = stack.pop()
                        region.append(q)
                        for r in self.neighbors[q]:
                            u = EMPTY if r in dead else g[r]
                            if u == EMPTY:
                                if not seen[r]:
                                    seen[r] = 1
                                    stack.append(r)
                            elif u == BLACK:
                                touch_b = True
                            elif u == WHITE:
                                touch_w = True
                    if touch_b and not touch_w:
                        black += len(region)
                    elif touch_w and not touch_b:
                        white += len(region)
        return black, white

    # ------------------------------------------------------------------
    # 终局：连续过手与死子判定（按《围棋简明规则》）
    # ------------------------------------------------------------------
    @property
    def finished(self):
        """双方各连续过手三次（合计 6 次）即终局。"""
        return self.pass_b >= 3 and self.pass_w >= 3

    def eyes(self, stones):
        """该棋块的眼数：被本方棋子（或棋盘边）完全围住的空区个数。"""
        return len(self._eye_regions(stones))

    def _eye_regions(self, stones):
        g = self.grid
        sset = set(stones)
        seen = set()
        regions = []
        for lib in self._libs_of(stones):
            if lib in seen:
                continue
            comp = set()
            stack = [lib]
            ok = True
            while stack:
                q = stack.pop()
                if q in comp:
                    continue
                comp.add(q)
                for r in self.neighbors[q]:
                    v = g[r]
                    if v == EMPTY:
                        stack.append(r)
                    elif v != WALL and r not in sset:
                        ok = False           # 碰到别的棋，不是眼
            seen |= comp
            if not ok:
                continue
            # 真眼还要求：空区不大，且每个空点都紧贴着本方棋子
            if len(comp) > 12:
                continue
            touch = True
            for q in comp:
                if not any(r in sset for r in self.neighbors[q]):
                    touch = False
                    break
            if touch:
                regions.append(comp)
        return regions

    def _libs_of(self, stones):
        g = self.grid
        out = []
        for s in stones:
            for q in self.neighbors[s]:
                if g[q] == EMPTY and q not in out:
                    out.append(q)
        return out

    def _big_eye_alive(self, comp):
        """单眼（大眼）能不能做出两只眼——按大眼气数表判断。

            1~2 点：死          （太小，做不出眼）
            3 点：直三、曲三    死（对方点中间）
            4 点：直四、曲四    活；方四、丁四 死
            5 点：直五、曲五    活；刀把五、花五 死
            6 点：直六、板六    活；葡萄六 少见，按活处理
            7 点以上：活
        """
        n = len(comp)
        if n <= 3:
            return False
        deg = {}
        for p in comp:
            deg[p] = sum(1 for q in self.neighbors[p] if q in comp)
        dmax = max(deg.values())
        if n == 4:
            xs = [self.xy(p)[0] for p in comp]
            ys = [self.xy(p)[1] for p in comp]
            w = max(xs) - min(xs) + 1
            h = max(ys) - min(ys) + 1
            if w == 2 and h == 2:        # 方四（2×2 方块）
                return False
            if dmax >= 3:                # 丁四
                return False
            return True                  # 直四 / 曲四
        if n == 5:
            return dmax < 3              # 刀把五 / 花五 死，直五 / 曲五 活
        return True

    def _is_seki(self, stones, color):
        """双活：双方各只有一只眼，所有气都互相共用，谁也吃不掉谁。

        只认最标准的双活形：本方剩下的气全与同一个对方棋块共用，且对方的气
        也全是与本方共用、对方不超过一只眼。单方面包围的死棋不会误判成双活。
        """
        g = self.grid
        opp = WHITE if color == BLACK else BLACK
        libs = self._libs_of(stones)
        if not libs:
            return False
        sset = set(stones)
        partners = set()
        for lib in libs:
            hit = None
            for q in self.neighbors[lib]:
                if g[q] == opp:
                    hit = q
                    break
            if hit is None:
                return False             # 还有独占的气，不是双活
            partners.add(hit)
            if len(partners) > 1:
                return False             # 跟好几块棋都共用气，按普通对杀处理
        pstones, _plibs = self.group(next(iter(partners)))
        for lib in self._libs_of(pstones):
            shared = any(q in sset for q in self.neighbors[lib])
            if not shared:
                return False             # 对方还有独占的气，说明它能脱手来吃我
        return len(self._eye_regions(pstones)) <= 1

    def dead_groups(self):
        """终局自动判死：没有两只眼，且气所在的空区被对方围住、小到做不出两眼。"""
        g = self.grid
        dead = set()
        done = set()
        for p in self.points:
            if g[p] == EMPTY or p in done:
                continue
            stones, _ = self.group(p)
            for s in stones:
                done.add(s)
            eye_regions = self._eye_regions(stones)
            if len(eye_regions) >= 2:        # 两眼以上是真活棋
                continue
            if len(eye_regions) == 1:
                # 单眼：先看大眼能不能自己做出第二只眼，再看是不是双活
                if self._big_eye_alive(eye_regions[0]):
                    continue
                if self._is_seki(stones, g[p]):
                    continue
            eyes = set()
            for comp in eye_regions:
                eyes |= comp
            region = set()
            stack = list(self._libs_of(stones))
            while stack:
                q = stack.pop()
                if q in region or g[q] != EMPTY:
                    continue
                region.add(q)
                for r in self.neighbors[q]:
                    if g[r] == EMPTY:
                        stack.append(r)
            open_pts = region - eyes          # 眼睛本身不算"活动空间"
            border_same = False
            for q in open_pts:
                for r in self.neighbors[q]:
                    if g[r] == g[p]:
                        border_same = True
                        break
                if border_same:
                    break
            if border_same:                   # 还能连回自己的棋，不算死
                continue
            if len(open_pts) <= 2 * len(stones) + 3:
                dead.update(stones)
        return dead

    def result(self, dead=None):
        """返回 (文字结果, 黑方总分, 白方总分)，白方已加贴目。"""
        b, w = self.score(dead)
        w += self.komi
        if b > w:
            return "黑胜 %.1f 目" % (b - w), b, w
        if w > b:
            return "白胜 %.1f 目" % (w - b), b, w
        return "和棋", b, w

    # ------------------------------------------------------------------
    # 辅助显示
    # ------------------------------------------------------------------
    def text_board(self):
        """ASCII 棋盘，便于命令行调试。"""
        g = self.grid
        chars = {EMPTY: ".", BLACK: "X", WHITE: "O"}
        rows = []
        for y in range(1, self.size + 1):
            line = []
            for x in range(1, self.size + 1):
                line.append(chars[g[y * self.W + x]])
            rows.append("%2d %s" % (y, " ".join(line)))
        header = "   " + " ".join(chr(ord('A') + i + (1 if i >= 8 else 0))
                                  for i in range(self.size))
        return header + "\n" + "\n".join(rows)
