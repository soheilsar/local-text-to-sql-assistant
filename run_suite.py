"""The same 66 + 51 questions, same prompt builder and same scoring, on one backend.

  set $env:DB_BACKEND to sqlite or postgres, then:   python run_suite.py
  after both backends have run:                      python run_suite.py compare

The 51 were already used once, so here they check parity. They are NOT a held-out evaluation.
"""
import json
import os
import sys
from pathlib import Path

from dev_tests import DEV_TESTS
from dev2_tests import DEV2_TESTS
from heldout_tests import HELDOUT_TESTS
from sealed_tests import SEALED_TESTS
from sealed2_tests import SEALED2_TESTS

PARTS = {"dev66": DEV_TESTS + HELDOUT_TESTS + DEV2_TESTS,
         "parity51": SEALED_TESTS + SEALED2_TESTS}
RUNS = Path(__file__).resolve().parent / "runs"


def check_database(run_query):
    """A stopped server would otherwise be scored as model failures."""
    rows = run_query("SELECT COUNT(*) FROM employee_sales")[1]
    if rows[0][0] != 400:
        raise SystemExit(f"Unexpected data: {rows[0][0]} sales instead of 400.")


def run():
    if not os.environ.get("DB_BACKEND"):
        raise SystemExit('Set the backend first, e.g.  $env:DB_BACKEND="sqlite"')
    from evaluate import evaluate, save_records
    from sql_assistant import ADAPTER, run_query

    backend = ADAPTER.dialect.name.lower()
    print("BACKEND:", ADAPTER.dialect.name)
    check_database(run_query)
    for part, tests in PARTS.items():
        print(f"\n##### {backend} {part}")
        records = evaluate(tests, retries=0, verbose=False)
        check_database(run_query)
        print("saved:", save_records(records, f"suite_{backend}_{part}"))


def latest(backend, part):
    files = sorted(RUNS.glob(f"*suite_{backend}_{part}_*.json"))
    if not files:
        raise SystemExit(f"No {part} run for {backend} in runs/.")
    return json.loads(files[-1].read_text(encoding="utf-8"))["records"]


def compare():
    for part in PARTS:
        a, b = latest("sqlite", part), latest("postgresql", part)
        print(f"\n##### {part}: SQLite {sum(r['ok'] for r in a)}/{len(a)}"
              f"  PostgreSQL {sum(r['ok'] for r in b)}/{len(b)}")
        print("different SQL:", sum(x["sql"] != y["sql"] for x, y in zip(a, b)))
        for x, y in zip(a, b):
            if x["ok"] != y["ok"]:
                winner = "SQLite" if x["ok"] else "PostgreSQL"
                print(f"\nonly {winner} passed: {x['q']}")
                for name, r in (("SQLite", x), ("PostgreSQL", y)):
                    print(f"  {name} [{r['category'] or 'PASS'}]: {r['sql']}")


if __name__ == "__main__":
    compare() if sys.argv[1:] == ["compare"] else run()