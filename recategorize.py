"""Rescores saved runs with the current safety check, scorer and categories. No model needed:
the saved SQL is executed again. The saved files are not changed.

  python recategorize.py runs/<file>.json [more files]
"""
import json

import sys
from pathlib import Path

from db.base import Blocked, QueryError
from sql_assistant import run_query, is_safe, BLOCKED
from evaluate import judge, categorize, print_summary
from dev_tests import DEV_TESTS
from heldout_tests import HELDOUT_TESTS
from dev2_tests import DEV2_TESTS
from sealed_tests import SEALED_TESTS
from sealed2_tests import SEALED2_TESTS

BY_QUESTION = {t["q"]: t for t in DEV_TESTS + HELDOUT_TESTS + DEV2_TESTS + SEALED_TESTS + SEALED2_TESTS}


def replay(sql):
    """The same (result, error) the assistant would produce for this SQL."""
    if sql.upper().startswith("CANNOT_ANSWER"):
        return None, "refused"
    if not is_safe(sql):
        return None, BLOCKED
    try:
        return run_query(sql), None
    except Blocked:
        return None, BLOCKED
    except QueryError as e:
        return None, str(e)


if len(sys.argv) < 2:
    sys.exit(__doc__)

for name in sys.argv[1:]:
    records = json.loads(Path(name).read_text(encoding="utf-8"))["records"]
    tests = [BY_QUESTION[r["q"]] for r in records]
    changed = []
    for t, r in zip(tests, records):
        result, error = replay(r["sql"])
        was = r["ok"]
        r["ok"], r["outcome"] = judge(t, r["sql"], result, error)
        r["category"] = categorize(t, r["sql"], r["outcome"], r["ok"])
        if was != r["ok"]:
            changed.append(f"{'now passes' if r['ok'] else 'now fails'}: {r['q']}")
    print(f"\n{name}: {sum(r['ok'] for r in records)}/{len(records)} passed")
    for line in changed:
        print(" ", line)
    for r in records:
        if not r["ok"]:
            print(f"[{r['category']}] {r['q']}\n    {r['sql']}")
    print_summary(tests, records)
