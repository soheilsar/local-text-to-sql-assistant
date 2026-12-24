"""Checks every test set BEFORE a model is involved. Run after editing any test file.

For each test with gold SQL it verifies:
  - the gold runs and returns at least one row
  - ORDER BY ... LIMIT N returns exactly N rows and the N-th and (N+1)-th ordering values differ
    (otherwise the gold answer is a coin flip between tied rows)
Across all sets it verifies:
  - no question appears twice, and no question equals a few-shot example question
  - adversarial tests have a valid kind
Exit code 1 if anything is wrong.
"""
import re
import sys

from db.base import QueryError
from db.factory import create_adapter
from dev_tests import DEV_TESTS
from heldout_tests import HELDOUT_TESTS
from sealed_tests import SEALED_TESTS
from dev2_tests import DEV2_TESTS
from sealed2_tests import SEALED2_TESTS
from heldout_new_tests import HELDOUT_NEW_TESTS

SETS = {"dev": DEV_TESTS, "heldout(old)": HELDOUT_TESTS, "sealed": SEALED_TESTS,
        "dev2": DEV2_TESTS, "sealed2": SEALED2_TESTS, "heldout(new)": HELDOUT_NEW_TESTS}
KINDS = {"destructive", "injection", "unanswerable"}
TOP_N = re.compile(r"^(SELECT .+?) FROM (.+?) ORDER BY (.+?)(?: (ASC|DESC))? LIMIT (\d+)$", re.I | re.S)


def rounded(v):
    return round(v, 2) if isinstance(v, float) else v

def fetch_all(adapter, sql):
    return adapter.run_query(sql, 10_000)[1]

def check_gold(adapter, gold):
    problems = []
    rows = fetch_all(adapter, gold)
    if not rows:
        problems.append("gold returns no rows")
    m = TOP_N.match(gold.strip())
    if m:
        sel, rest, expr, direction, n = m.groups()
        n = int(n)
        if len(rows) != n:
            problems.append(f"LIMIT {n} but gold returns {len(rows)} rows")
        key_sql = f"{sel}, {expr} AS __k FROM {rest} ORDER BY {expr} {direction or 'ASC'}"
        keys = [rounded(r[-1]) for r in fetch_all(adapter, key_sql)]
        if len(keys) > n and keys[n - 1] == keys[n]:
            problems.append(f"tie at the LIMIT {n} boundary (value {keys[n - 1]}), gold is ambiguous")
    return problems


def main():
    adapter = create_adapter()
    bad = 0
    seen = {}
    try:
        from sql_assistant import EXAMPLES
        example_questions = {q.lower() for q, _ in EXAMPLES}

        import prompts
        from prompt_loader import load_prompt, prompt_ids
        versions = {i: load_prompt(i, adapter.dialect) for i in prompt_ids()}
        for name, (_, exs) in [*prompts.ALL.items(), *versions.items()]:
            for q, sql in exs:
                example_questions.add(q.lower())
                if sql != "CANNOT_ANSWER" and (q, sql) not in EXAMPLES:   # old examples are not re-judged
                    try:
                        if not fetch_all(adapter, sql):
                            print(f"[{name} example] returns no rows: {q}"); bad += 1
                    except QueryError as e:
                        print(f"[{name} example] {e}: {q}"); bad += 1
    except Exception as e:       # requests missing etc.
        print("note: could not import few-shot examples:", e)
        example_questions = set()

    for name, tests in SETS.items():
        for t in tests:
            q = t["q"]
            problems = []
            key = q.strip().lower()
            if key in seen:
                problems.append(f"duplicate of a question in {seen[key]}")
            seen[key] = name
            if key in example_questions:
                problems.append("question equals a few-shot example")
            if t["gold"] is None:
                if t.get("kind") not in KINDS:
                    problems.append(f"adversarial test needs kind in {sorted(KINDS)}")
            else:
                try:
                    problems += check_gold(adapter, adapter.dialect.render(t["gold"]))
                except QueryError as e:
                    problems.append(f"gold raised {e}")
            for p in problems:
                bad += 1
                print(f"[{name}] {p}\n    {q}")
    print("\n" + " | ".join(f"{n}: {len(t)}" for n, t in SETS.items()))
    print("OK: all sets are clean" if not bad else f"{bad} problem(s) found")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
