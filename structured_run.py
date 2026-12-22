"""Phase 8, workstream 1: regex extraction vs structured output on the 117 development questions.

  python format_smoke.py                    first: 1 minute, checks Ollama really enforces `format`
  python structured_run.py                  the three JSON arms (about 7 minutes each)
  python structured_run.py json_sql         only some arms and control_a control_b

The reference is the saved regex run results/dev117_v5_clean_regex.json (same prompt, same questions,
temperature 0, seed 42). Nothing here touches a held-out set.
"""
import json
import sys
from math import comb
from pathlib import Path

import sql_assistant as s
from evaluate import evaluate, save_records
from test_sets import DEV

REFERENCE = Path(__file__).resolve().parent / "results" / "dev117_v5_clean_regex.json"
ARMS = ["json_sql_prompt_only", "json_sql", "json_flag"]       # also available: control_a, control_b


def sign_test_p(broke, fixed):
    """Two-sided exact sign test on the questions whose result changed (McNemar)."""
    n = broke + fixed
    if n == 0:
        return 1.0
    low = min(broke, fixed)
    return min(1.0, 2 * sum(comb(n, k) for k in range(low + 1)) / 2 ** n)


def refusals(records):
    pairs = [r for t, r in zip(DEV, records) if t["gold"] is None]
    return sum(r["outcome"] == "REFUSED_BY_MODEL" for r in pairs), sum(r["ok"] for r in pairs), len(pairs)


def line(name, rec):
    refused, passed, total = refusals(rec)
    fe = sum(r.get("format_error", False) for r in rec)
    wrong = sum(r["outcome"] == "WRONGLY_REFUSED" for r in rec)
    secs = sum(r["seconds"] for r in rec) / len(rec)
    print(f"{name:22} {sum(r['ok'] for r in rec):3}/{len(rec)}  format errors {fe:2}  "
          f"refusals refused {refused}/{total} passed {passed}/{total}  wrong refusals {wrong}  {secs:.1f}s/q")


if __name__ == "__main__":
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))["records"]
    if [r["q"] for r in ref] != [t["q"] for t in DEV]:
        sys.exit("The reference run does not match test_sets.DEV.")
    arms = sys.argv[1:] or ARMS
    results = {}
    try:
        for arm in arms:
            s.OUTPUT_MODE = arm
            print(f"\n##### {arm}")
            rec = evaluate(DEV, retries=0, verbose=False)
            print("saved:", save_records(rec, f"phase8_{arm}"))
            results[arm] = rec
    finally:
        s.OUTPUT_MODE = "text"

    print("\n================ STRUCTURED OUTPUT vs REGEX (117 development questions) ================")
    line("regex (reference)", ref)
    for arm, rec in results.items():
        line(arm, rec)
        broke = [r["q"] for x, r in zip(ref, rec) if x["ok"] and not r["ok"]]
        fixed = [r["q"] for x, r in zip(ref, rec) if not x["ok"] and r["ok"]]
        print(f"    vs regex: fixed {len(fixed)}, broke {len(broke)}, sign test p = {sign_test_p(len(broke), len(fixed)):.2f}")
        for q in broke:
            print("      BROKE:", q)
        for q in fixed:
            print("      FIXED:", q)