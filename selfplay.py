# -*- coding: utf-8 -*-
"""selfplay.py —— AI 自我对弈与双引擎对比实验

示例：
    python selfplay.py --size 9 --black mcts --white ab --limit 1
        --sgf demo_game.sgf --png demo_board.png
    python selfplay.py --bench 6 --size 9 --limit 0.5 --csv benchmark.csv
"""

import argparse
import csv
import time

from goboard import Board, BLACK, WHITE
from ai_mcts import MCTS
from ai_alphabeta import AlphaBeta
from katago_engine import KataGoEngine
import sgf


def make_engine(name, color, limit, seed=None):
    name = name.lower()
    if name in ("katago", "kata", "神经网络"):
        return KataGoEngine(visits=max(100, int(limit * 500)))
    if name in ("mcts", "蒙特卡洛", "mc"):
        return MCTS(color=color, time_limit=limit, seed=seed)
    if name in ("ab", "alphabeta", "α-β"):
        return AlphaBeta(color=color, depth=6, width=10, time_limit=limit)
    raise ValueError("未知引擎：%s" % name)


def play_game(size=9, black="mcts", white="ab", limit=1.0,
              max_moves=500, verbose=True, seed=None, opening=0):
    """双方均由 AI 执子，返回对局结果。

    seed    —— 随机种子，用于复现某一局；
    opening —— 开局随机落子数（用于对比实验中打散开局，避免各局重复同一盘棋）。
    """
    import random
    rng = random.Random(seed)
    board = Board(size)
    engines = {BLACK: make_engine(black, BLACK, limit, seed),
               WHITE: make_engine(white, WHITE, limit, seed)}
    times = []
    t_start = time.time()

    for _ in range(opening):                # 随机开局，保证各局的棋路不同
        moves = [p for p in board.legal_moves(board.to_move)
                 if not board.is_repetition(board.to_move, p)]
        if not moves:
            break
        board.play(board.to_move, rng.choice(moves))

    while not board.finished and board.move_count < max_moves:
        color = board.to_move
        t0 = time.time()
        res = engines[color].search(board)
        times.append(time.time() - t0)
        move = res["move"]
        if (move != -1 and
                (not board.is_legal(color, move) or
                 board.is_repetition(color, move))):
            legal = [p for p in board.legal_moves(color)
                     if not board.is_repetition(color, p)]
            move = rng.choice(legal) if legal else -1
        ok, _ = board.play(color, move)
        if not ok:
            board.play(color, -1)
        if verbose and board.move_count % 10 == 0:
            print("  第 %3d 手，用时 %.2fs，局面 黑 %.0f : 白 %.0f"
                  % (board.move_count, times[-1], *board.score()))

    for engine in engines.values():
        if hasattr(engine, "stop"):
            engine.stop()
    finished = board.finished
    dead = board.dead_groups() if finished else set()
    text, b, w = board.result(dead)
    winner = BLACK if b > w else (WHITE if w > b else 0)
    return {
        "board": board,
        "winner": winner,
        "text": text,
        "moves": board.move_count,
        "black_area": b,
        "white_area": w,
        "avg_time": sum(times) / max(1, len(times)),
        "total_time": time.time() - t_start,
        "black": black,
        "white": white,
        "finished": finished,
        "cutoff": not finished,
    }


def benchmark(games=6, size=9, limit=0.5, csv_path=None, opening=4):
    """MCTS 与 α-β 交替执黑，统计胜率与平均用时。"""
    rows = []
    mcts_wins = ab_wins = draws = 0
    for i in range(games):
        if i % 2 == 0:
            black, white = "mcts", "ab"
        else:
            black, white = "ab", "mcts"
        print("第 %d 局：黑=%s  白=%s" % (i + 1, black, white))
        r = play_game(size=size, black=black, white=white, limit=limit,
                      verbose=False, seed=1000 + i, opening=opening)
        win_name = "draw" if r["winner"] == 0 else (r["black"] if r["winner"] == BLACK else r["white"])
        if win_name == "mcts":
            mcts_wins += 1
        elif win_name == "ab":
            ab_wins += 1
        else:
            draws += 1
        suffix = "（达到手数上限，仅作截断评估）" if r["cutoff"] else ""
        print("  -> %s%s，共 %d 手，平均每手 %.2fs" %
              (r["text"], suffix, r["moves"], r["avg_time"]))
        rows.append([i + 1, size, black, white, r["moves"], r["black_area"],
                     r["white_area"], r["text"], round(r["avg_time"], 3),
                     round(r["total_time"], 2)])

    print("\n合计：MCTS 胜 %d 局，α-β 胜 %d 局，和棋 %d 局" % (mcts_wins, ab_wins, draws))
    if csv_path:
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["局次", "棋盘", "黑方", "白方", "手数", "黑目", "白目",
                        "结果", "平均每手耗时(s)", "总耗时(s)"])
            w.writerows(rows)
        print("结果已写入", csv_path)
    return mcts_wins, ab_wins, draws


def main():
    ap = argparse.ArgumentParser(description="AI 自我对弈 / 引擎对比")
    ap.add_argument("--size", type=int, default=9)
    ap.add_argument("--black", default="mcts")
    ap.add_argument("--white", default="ab")
    ap.add_argument("--limit", type=float, default=1.0,
                    help="每手思考秒数；KataGo 按 500 次/秒折算访问数")
    ap.add_argument("--bench", type=int, default=0, help="对比实验局数")
    ap.add_argument("--opening", type=int, default=4, help="对比实验的随机开局手数")
    ap.add_argument("--sgf", default="")
    ap.add_argument("--png", default="")
    ap.add_argument("--csv", default="")
    args = ap.parse_args()

    if args.bench:
        benchmark(args.bench, args.size, args.limit, args.csv or None, args.opening)
        return

    result = play_game(args.size, args.black, args.white, args.limit)
    board = result["board"]
    print(board.text_board())
    print("%s：%s（共 %d 手，平均每手 %.2fs）" %
          ("终局" if result["finished"] else "截断评估（未终局）",
           result["text"], result["moves"], result["avg_time"]))
    if args.sgf:
        with open(args.sgf, "w", encoding="utf-8") as f:
            result_text = result["text"] if result["finished"] else "Void"
            f.write(sgf.to_sgf(board, "MCTS", "AlphaBeta", result_text))
        print("棋谱：", args.sgf)
    if args.png:
        import render
        render.render_board(board, args.png, cell=52, show_numbers=True,
                            title="AI 自对弈终局 · %s" % result["text"])
        print("图片：", args.png)


if __name__ == "__main__":
    try:
        main()
    finally:
        pass
