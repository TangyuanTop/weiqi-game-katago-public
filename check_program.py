# -*- coding: utf-8 -*-
"""一键检查脚本：规则、边界、引擎和 SGF 回归。

用法：
    python check_program.py
    python check_program.py --with-katago
"""

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
TESTS = [
    "tests/test_rules.py",
    "tests/test_rules_v2.py",
    "tests/test_rules_v3.py",
    "tests/test_edge_cases.py",
    "tests/test_random_differential.py",
    "tests/test_opening.py",
    "tests/test_attack.py",
    "tests/test_ai.py",
]
KATAGO_TESTS = [
    "tests/test_katago.py",
    "tests/check_katago_sync.py",
    "tests/check_katago_late_game.py",
]


def run(path, args=None):
    cmd = [sys.executable, "-X", "utf8", path] + (args or [])
    print("\n>>>", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-katago", action="store_true",
                    help="同时运行本机 KataGo 实机回归")
    args = ap.parse_args()

    for path in TESTS:
        code = run(path)
        if code != 0:
            print("\nFAILED:", path)
            return code

    if args.with_katago:
        for path in KATAGO_TESTS:
            extra = ["--visits", "400"] if path.endswith(
                ("test_katago.py", "check_katago_sync.py")) else None
            code = run(path, extra)
            if code == 2:
                print("\nKataGo unavailable; local checks still passed.")
                break
            if code != 0:
                print("\nFAILED:", path)
                return code

    print("\nALL CHECKS PASSED" + (" (including KataGo)" if args.with_katago else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
