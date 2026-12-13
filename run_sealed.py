"""The single held-out run: the 51 sealed questions on the frozen prompt.

  python run_sealed.py

Refuses to run if a sealed result already exists. Change nothing and rerun nothing after seeing it.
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
