# -*- coding: utf-8 -*-
"""make_figures.py —— 生成设计说明文档用的插图

    图1_系统结构.png   —— 程序的分层模块结构
    图3_对战结果.png   —— 双引擎对战各局目差（读取 benchmark.csv）

    python tools/make_figures.py
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "文档素材")


def structure(path):
    fig, ax = plt.subplots(figsize=(8.2, 5.6), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")

    layers = [
        ("界面层", 9.0, "#dbe7f3", [("main.py  程序入口与命令行对局", 0.9, 3.9),
                                   ("gui.py  tkinter 图形界面", 5.0, 4.0)]),
        ("引擎层", 7.0, "#e6efe0", [("ai_mcts.py\nMCTS / PUCT", 0.9, 2.6),
                                   ("ai_alphabeta.py\n极大极小 + α-β", 3.7, 2.9),
                                   ("selfplay.py\n自对弈与对比实验", 6.9, 2.1)]),
        ("战术层", 5.0, "#e3eef7", [("referee.py\n超级劫·停手·脱先·收官", 0.9, 3.3),
                                   ("aitactics.py\n紧气 · 围吃", 4.45, 2.6),
                                   ("opening.py\n开局库", 7.35, 1.95)]),
        ("规则层", 3.0, "#f6e8d8", [("goboard.py   棋盘 · 气 · 提子 · 禁着 · 劫与超级劫 · 数子", 0.9, 8.1)]),
        ("工具层", 1.0, "#eee6f0", [("sgf.py  棋谱读写", 0.9, 2.6),
                                   ("render.py  棋盘 PNG 渲染", 3.7, 3.2)]),
    ]

    for name, y, color, boxes in layers:
        ax.add_patch(FancyBboxPatch((0.35, y - 0.75), 9.0, 1.5,
                                    boxstyle="round,pad=0.02,rounding_size=0.12",
                                    linewidth=1.0, edgecolor="#999999", facecolor=color, zorder=1))
        ax.text(0.45, y + 0.95, name, fontsize=10, color="#333333", weight="bold", zorder=3)
        for label, x, w in boxes:
            ax.add_patch(FancyBboxPatch((x, y - 0.32), w, 0.64,
                                        boxstyle="round,pad=0.02,rounding_size=0.06",
                                        linewidth=0.9, edgecolor="#7f8c8d",
                                        facecolor="white", zorder=2))
            ax.text(x + w / 2, y - 0.02, label, ha="center", va="center",
                    fontsize=8.5, color="#222222", linespacing=1.4, zorder=3)

    def arrow(x1, y1, x2, y2):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                     mutation_scale=12, linewidth=1.0,
                                     color="#5d6d7e", zorder=4))

    arrow(3.0, 8.25, 3.0, 7.75)      # 界面层 -> 引擎层
    arrow(3.0, 6.25, 3.0, 5.75)      # 引擎层 -> 战术层
    arrow(3.0, 4.25, 3.0, 3.75)      # 战术层 -> 规则层
    arrow(3.0, 1.75, 3.0, 2.25)      # 工具层 -> 规则层（读写棋谱、渲染都依赖规则层的棋盘对象）

    ax.set_ylim(0, 10.2)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def bench_chart(csv_path, path):
    rows = []
    with open(csv_path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    labels, mcts_diff, ab_diff = [], [], []
    for r in rows:
        b, w = float(r["黑目"]), float(r["白目"])
        d = b - w - 7.5                    # 黑方相对白方的目差（已含贴目）
        is_mcts_black = r["黑方"].lower() == "mcts"
        labels.append("第%s局\n%s执黑" % (r["局次"], "MCTS" if is_mcts_black else "α-β"))
        mcts_diff.append(d if is_mcts_black else -d)
        ab_diff.append(-d if is_mcts_black else d)

    fig, ax = plt.subplots(figsize=(7.4, 3.6), dpi=200)
    x = range(len(rows))
    ax.bar([i - 0.19 for i in x], mcts_diff, width=0.38, label="MCTS 的目差", color="#8fb8de")
    ax.bar([i + 0.19 for i in x], ab_diff, width=0.38, label="α-β 的目差", color="#e3a869")
    ax.axhline(0, color="#555555", linewidth=0.8)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("终局目差（正值为该方领先）", fontsize=9)
    ax.set_ylim(-95, 95)
    ax.legend(fontsize=8.5, frameon=False, loc="upper right")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(labelsize=8)
    ax.set_title("每手 0.3 秒、9 路棋盘、随机开局 4 手", fontsize=9, color="#444444")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    structure(os.path.join(OUT, "图1_系统结构.png"))
    print("已生成 图1_系统结构.png")
    csv_path = os.path.join(ROOT, "benchmark.csv")
    if len(sys.argv) > 1:
        csv_path = sys.argv[1]
    if os.path.exists(csv_path):
        bench_chart(csv_path, os.path.join(OUT, "图3_对战结果.png"))
        print("已生成 图3_对战结果.png")
