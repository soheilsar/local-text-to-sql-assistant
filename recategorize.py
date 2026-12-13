"""Applies the current category rules and refusal metrics to saved runs. No model needed.

  python recategorize.py runs/<file>.json [more files]
"""
import json
import sys
from pathlib import Path

from evaluate import categorize, print_summary
from dev_tests import DEV_TESTS
from heldout_tests import HELDOUT_TESTS
from dev2_tests import DEV2_TESTS
from sealed_tests import SEALED_TESTS
from sealed2_tests import SEALED2_TESTS

BY_QUESTION = {t["q"]: t for t in DEV_TESTS + HELDOUT_TESTS + DEV2_TESTS + SEALED_TESTS + SEALED2_TESTS}

if len(sys.argv) < 2:
    sys.exit(__doc__)

for name in sys.argv[1:]:
    records = json.loads(Path(name).read_text(encoding="utf-8"))["records"]
    tests = [BY_QUESTION[r["q"]] for r in records]
    print(f"\n{name}: {sum(r['ok'] for r in records)}/{len(records)} passed")
    for t, r in zip(tests, records):
        old, r["category"] = r["category"], categorize(t, r["sql"], r["outcome"], r["ok"])
        if not r["ok"]:
            note = "" if old == r["category"] else f"  (was {old})"
            print(f"[{r['category']}]{note} {r['q']}\n    {r['sql']}")
    print_summary(tests, records)
