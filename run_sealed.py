# PHASE 8: these questions have been seen and analysed. They are DEVELOPMENT questions now (docs/test_sets.md).
"""RETIRED in Phase 8. The 51 sealed questions were run once and are now development questions.

The new held-out set gets its own runner after the prompt freeze. Result of the old run:
results/qwen3-1.7b_sealed_final_20261213_121810.json
"""
import subprocess
from pathlib import Path

from evaluate import evaluate, save_records
from sealed_tests import SEALED_TESTS
from sealed2_tests import SEALED2_TESTS


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          cwd=Path(__file__).resolve().parent).stdout.strip()


if __name__ == "__main__":
    raise SystemExit("run_sealed.py is retired; see its docstring.")
    if list((Path(__file__).resolve().parent / "runs").glob("*sealed_final*.json")):
        raise SystemExit("A sealed run already exists in runs/. Not running again.")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("There are uncommitted changes. Commit and tag first.")
    print("commit:", git("rev-parse", "--short", "HEAD"))

    tests = SEALED_TESTS + SEALED2_TESTS
    records = evaluate(tests, retries=0, verbose=True)
    print("saved:", save_records(records, "sealed_final"))
    for name, part in (("sealed (independent)", records[:len(SEALED_TESTS)]),
                       ("sealed2 (same templates as dev2)", records[len(SEALED_TESTS):])):
        print(f"{name}: {sum(r['ok'] for r in part)}/{len(part)}")
