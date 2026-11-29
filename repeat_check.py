"""Runs the same configuration several times and reports questions whose SQL changed."""
from evaluate import evaluate
from dev_tests import DEV_TESTS
from heldout_tests import HELDOUT_TESTS

RUNS = 3
tests = DEV_TESTS + HELDOUT_TESTS
runs = [evaluate(tests, verbose=False) for _ in range(RUNS)]

unstable = 0
for i, t in enumerate(tests):
    sqls = {r[i]["sql"] for r in runs}
    oks = [r[i]["ok"] for r in runs]
    if len(sqls) > 1 or len(set(oks)) > 1:
        unstable += 1
        print(f"UNSTABLE | {t['q']}")
        for s in sqls:
            print("    ", s)
print(f"\n{unstable} of {len(tests)} questions changed between {RUNS} runs")
