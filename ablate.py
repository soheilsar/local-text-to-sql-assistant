"""Rule ablation: remove one prompt rule at a time and record which development tests flip.

Runs the 25 development questions (dev + old held-out) once for the baseline and once per variant.
About 10 runs x 25 questions x 3 s = roughly 12 minutes. The sealed set is NOT used here.
A flip of one question can be noise (the "top 10 employees" question is flaky): repeat any
variant that looks interesting before believing it.
"""
import sql_assistant as s
from evaluate import evaluate, save_records
from dev_tests import DEV_TESTS
from heldout_tests import HELDOUT_TESTS

TESTS = DEV_TESTS + HELDOUT_TESTS
BASE_PROMPT = s.SYSTEM_PROMPT

head, rules_block = BASE_PROMPT.split("Rules:\n", 1)
RULES = [line for line in rules_block.strip().split("\n") if line.startswith("- ")]


def prompt_without(index):
    kept = [r for i, r in enumerate(RULES) if i != index]
    return head + "Rules:\n" + "\n".join(kept) + "\n"


def run(label, prompt):
    s.SYSTEM_PROMPT = prompt          # build_messages() reads this global on every call
    s.PROMPT_ID = "ablate:" + label.split(":")[0]
    print(f"\n##### {label}")
    records = evaluate(TESTS, retries=0, verbose=False)
    save_records(records, "ablate_" + label.split(":")[0].replace(" ", ""))
    return records


if __name__ == "__main__":
    try:
        baseline = run("baseline", BASE_PROMPT)
        base_ok = [r["ok"] for r in baseline]
        summary = []
        variants = [(f"rule{i + 1}: {rule[:60]}", prompt_without(i)) for i, rule in enumerate(RULES)]
        variants.append(("norules: all rules removed", head.rstrip() + "\n"))
        for label, prompt in variants:
            recs = run(label, prompt)
            broke = [r["q"] for r, b in zip(recs, base_ok) if b and not r["ok"]]
            fixed = [r["q"] for r, b in zip(recs, base_ok) if not b and r["ok"]]
            summary.append((label, sum(r["ok"] for r in recs), broke, fixed))
    finally:
        s.SYSTEM_PROMPT = BASE_PROMPT

    print("\n================ ABLATION SUMMARY ================")
    print(f"baseline: {sum(base_ok)}/{len(TESTS)}")
    for label, score, broke, fixed in summary:
        print(f"\n{label}\n  score {score}/{len(TESTS)}  (broke {len(broke)}, fixed {len(fixed)})")
        for q in broke:
            print("   BROKE:", q)
        for q in fixed:
            print("   FIXED:", q)
