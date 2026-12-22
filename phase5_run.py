"""Phase 5 runner: runs the prompt ladder v0..v3 on the development questions and reports flips.

  python phase5_run.py              all variants, about 66 questions x 4 x 3 s = 13 minutes
  python phase5_run.py v0 v1        only some variants (the first one is the reference)
  python phase5_run.py v3 v3_again a_schema a_examples a_rules    controls, see prompts.py

Development questions = dev + old held-out + dev2. The sealed sets are NOT used here.
A single flip is noise; look at net flips between steps and repeat anything interesting.
"""
import sys
import sql_assistant as s
from evaluate import evaluate, save_records
from dev_tests import DEV_TESTS
from heldout_tests import HELDOUT_TESTS
from dev2_tests import DEV2_TESTS
import prompts
from prompt_loader import load_prompt, prompt_ids

TESTS = DEV_TESTS + HELDOUT_TESTS + DEV2_TESTS
CATS = ("ROUTING", "LOGIC_DIALECT", "SILENT", "OVER_REFUSAL")


def run(name):
    if name in prompt_ids():                   # YAML first; prompts.py is the Phase 5 history
        prompt, examples = load_prompt(name, s.ADAPTER.dialect)
    else:
        prompt, examples = prompts.ALL[name]
    s.SYSTEM_PROMPT, s.EXAMPLES, s.PROMPT_ID = prompt, examples, name
    print(f"\n##### {name}")
    records = evaluate(TESTS, retries=0, verbose=False)
    print("saved:", save_records(records, f"phase5_{name}"))
    return records


def flips(a, b):
    broke = [r["q"] for x, r in zip(a, b) if x["ok"] and not r["ok"]]
    fixed = [r["q"] for x, r in zip(a, b) if not x["ok"] and r["ok"]]
    return broke, fixed


if __name__ == "__main__":
    names = sys.argv[1:] or prompt_ids()
    saved = (s.SYSTEM_PROMPT, s.EXAMPLES, s.PROMPT_ID)
    results = {}
    try:
        for n in names:
            results[n] = run(n)
    finally:
        s.SYSTEM_PROMPT, s.EXAMPLES, s.PROMPT_ID = saved

    print("\n================ PHASE 5 SUMMARY ================")
    print(f"{len(TESTS)} development questions. Reference = {names[0]}")
    for i, n in enumerate(names):
        r = results[n]
        cats = ", ".join(f"{c} {sum(x['category'] == c for x in r)}" for c in CATS)
        print(f"\n{n}: {sum(x['ok'] for x in r)}/{len(TESTS)}  ({cats})")
        if i:
            for label, ref in (("vs previous", results[names[i - 1]]), ("vs reference", results[names[0]])):
                broke, fixed = flips(ref, r)
                print(f"  {label}: fixed {len(fixed)}, broke {len(broke)}")
                if label == "vs previous":
                    for q in fixed:
                        print("    FIXED:", q)
                    for q in broke:
                        print("    BROKE:", q)
