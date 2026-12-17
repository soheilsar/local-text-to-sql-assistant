"""Runs every gold query on SQLite and PostgreSQL and compares the rows. No model involved."""
import math

from db.factory import create_adapter
from dev_tests import DEV_TESTS
from dev2_tests import DEV2_TESTS
from heldout_tests import HELDOUT_TESTS
from sealed_tests import SEALED_TESTS
from sealed2_tests import SEALED2_TESTS

BACKENDS = ("sqlite", "postgres")
TOLERANCE = 1e-6      # float (SQLite) and exact numeric (PostgreSQL) differ in the last digits
ALL_ROWS = 10_000


def same_row(a, b):
    return len(a) == len(b) and all(
        math.isclose(x, y, rel_tol=0, abs_tol=TOLERANCE)
        if isinstance(x, float) and isinstance(y, float) else x == y
        for x, y in zip(a, b))


def same_rows(a, b, ordered):
    if len(a) != len(b):
        return False
    if ordered:
        return all(map(same_row, a, b))
    remaining = list(b)
    for row in a:
        match = next((i for i, other in enumerate(remaining) if same_row(row, other)), None)
        if match is None:
            return False
        remaining.pop(match)
    return True


def main():
    adapters = [create_adapter(name) for name in BACKENDS]
    compared = bad = 0
    for test in DEV_TESTS + DEV2_TESTS + HELDOUT_TESTS + SEALED_TESTS + SEALED2_TESTS:
        if not test["gold"]:
            continue                  # refusal tests have no gold query
        compared += 1
        ordered = test.get("ordered", "order by" in test["gold"].lower())
        try:
            first, second = (a.run_query(a.dialect.render(test["gold"]), ALL_ROWS)[1] for a in adapters)
        except Exception as e:
            print("ERROR:", test["q"], "->", e); bad += 1
            continue
        if not same_rows(first, second, ordered):
            print("MISMATCH:", test["q"]); bad += 1
    print(f"{compared} gold queries compared, {bad} problem(s)")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()