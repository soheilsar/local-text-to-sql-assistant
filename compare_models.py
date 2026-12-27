"""Phase 8, workstream 3: one model on the 117 development and the new held-out questions, with timing and
hardware logging. One model per run, under comparable conditions.

  python compare_models.py qwen3:1.7b                 json_flag (the frozen configuration)
  python compare_models.py qwen3:4b
  python compare_models.py qwen3:1.7b --mode=text     the pre-declared secondary run (docs/phase8_plan.md)
  python compare_models.py qwen3:4b --dry-run         5 development questions only, no guards, writes to runs/

A real run refuses to start unless: the working tree is clean, the tag eval-frozen-v2 exists and the frozen
files equal the tag, the prompt hash equals the frozen hash, the combination is one of the three declared
above, and no result file exists for it yet. The held-out questions are run once per combination.
Commit each result before starting the next run.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import psutil
import requests

import sql_assistant as s
import evaluate as ev
import hwmon
from check_independence import THRESHOLD, jaccard, skeleton, words
from heldout_new_tests import HELDOUT_NEW_TESTS
from stats_util import time_stats, wilson
from test_sets import DEV

ROOT = Path(__file__).resolve().parent
TAG = "eval-frozen-v2"
FROZEN_PATHS = ["sql_assistant.py", "prompt_loader.py", "prompt_versions/v5_clean.yaml", "evaluate.py", "db"]
ALLOWED = {("qwen3:1.7b", "json_flag"): "4c72db003b07", ("qwen3:4b", "json_flag"): "4c72db003b07",
           ("qwen3:1.7b", "text"): "752dc7608509"}
# Unanswerable held-out questions whose concept also appears in the development set (fixed before any run).
CONCEPT_OVERLAP = {
    "What profit margin did we make on Monitor sales?", "Which customers bought the most from us?",
    "How many items were returned by buyers in September?", "Who manages the Wholesale department?",
    "What is each salesperson's base salary?", "What commission is owed to Leila?",
}
MIN_FREE_MB = 2300    # real runs start only from a clean machine; both models must start from similar free RAM


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT)


def guard_problems(model, mode, out_path):
    problems = []
    if (model, mode) not in ALLOWED:
        problems.append(f"{model} with output {mode} is not one of the declared runs: {sorted(ALLOWED)}")
    if git("status", "--porcelain").stdout.strip():
        problems.append("the working tree has uncommitted or untracked files: commit them first")
    if git("rev-parse", "-q", "--verify", f"refs/tags/{TAG}").returncode != 0:
        problems.append(f"tag {TAG} does not exist")
    elif git("diff", "--quiet", TAG, "--", *FROZEN_PATHS).returncode != 0:
        problems.append(f"frozen files differ from tag {TAG}: {FROZEN_PATHS}")
    if out_path.exists():
        problems.append(f"{out_path.name} exists: this combination has already been run on the held-out set")
    return problems


def flagged_questions():
    """Held-out questions that fail the independence filter (same rule as check_independence.py)."""
    dev_words = [words(t["q"]) for t in DEV]
    dev_skeletons = {skeleton(t["gold"]) for t in DEV if t["gold"]}
    flagged = set()
    for t in HELDOUT_NEW_TESTS:
        overlap = max(jaccard(words(t["q"]), w) for w in dev_words) >= THRESHOLD
        if overlap or (t["gold"] and skeleton(t["gold"]) in dev_skeletons):
            flagged.add(t["q"])
    return flagged


def stop_all_models():
    ps = hwmon.run_text(["ollama", "ps"])
    if ps is None:
        print("WARNING: the ollama command was not found; cannot unload models or sample `ollama ps`")
        return None
    for line in ps.splitlines()[1:]:
        if line.strip():
            subprocess.run(["ollama", "stop", line.split()[0]], capture_output=True)
    time.sleep(3)
    return hwmon.run_text(["ollama", "ps"])

def biggest_processes(n=6):
    rows = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            rows.append((p.info["memory_info"].rss, p.info["name"]))
        except (psutil.NoSuchProcess, psutil.AccessDenied, AttributeError, TypeError):
            pass
    return [f"{name} {rss // 2 ** 20} MB" for rss, name in sorted(rows, reverse=True)[:n]]

def describe(name, records, tests_by_q):
    passed = sum(r["ok"] for r in records)
    lo, hi = wilson(passed, len(records))
    t = time_stats([r["seconds"] for r in records])
    answerable = [r for r in records if tests_by_q[r["q"]]["gold"]]
    refusals = [r for r in records if not tests_by_q[r["q"]]["gold"]]
    print(f"{name:26} {passed:3}/{len(records):<3} {100 * passed / len(records):5.1f}%  95% CI {100 * lo:.0f}-{100 * hi:.0f}%  "
          f"answerable {sum(r['ok'] for r in answerable)}/{len(answerable)}  refusals passed {sum(r['ok'] for r in refusals)}/{len(refusals)} "
          f"(refused by model {sum(r['outcome'] == 'REFUSED_BY_MODEL' for r in refusals)})  "
          f"s/q mean {t['mean']:.1f} median {t['median']:.1f} p95 {t['p95']:.1f}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    mode = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--mode=")), "json_flag")
    dry = "--dry-run" in sys.argv
    if len(args) != 1:
        sys.exit(__doc__)
    model = args[0]
    tag = f"{model.replace(':', '-')}_{mode}"
    out_path = ROOT / ("runs" if dry else "results") / f"{'dryrun_' if dry else 'compare_'}{tag}.json"
    hw_path = out_path.with_name(out_path.stem + "_hw.csv")

    s.MODEL, s.OUTPUT_MODE = model, mode
    if ev.ollama_version() == "unknown":
        sys.exit(f"Ollama is not reachable at {s.OLLAMA_URL}: start it first (the Ollama app, or `ollama serve` in another window).")
    if not dry:
        problems = guard_problems(model, mode, out_path)
        if (model, mode) in ALLOWED and ev.prompt_hash() != ALLOWED[(model, mode)]:
            problems.append(f"prompt hash {ev.prompt_hash()} is not the frozen {ALLOWED[(model, mode)]}")
        if problems:
            sys.exit("REFUSED:\n  - " + "\n  - ".join(problems))
    out_path.parent.mkdir(exist_ok=True)

    timeouts = []
    real_chat = s.chat

    def timed_chat(messages):
        try:
            return real_chat(messages)
        except requests.exceptions.Timeout:      # a boundary finding, not a crash: count it as a failed answer
            timeouts.append(messages[-1]["content"])
            return ""
    s.chat = timed_chat

    print("Unloading models ...")
    ps_before = stop_all_models()
    print("ollama ps before the run:", repr(ps_before))
    battery = psutil.sensors_battery()
    conditions = {
        "ram_available_mb_at_start": round(psutil.virtual_memory().available / 2 ** 20),
        "ram_total_mb": round(psutil.virtual_memory().total / 2 ** 20),
        "gpu_at_start": hwmon.gpu_sample(),
        "on_ac_power": battery.power_plugged if battery else None,
        "ollama_show": hwmon.run_text(["ollama", "show", model]),
        "ollama_modelfile": hwmon.run_text(["ollama", "show", model, "--modelfile"]),
        "ollama_ps_before": ps_before,
        "git_commit": git("rev-parse", "HEAD").stdout.strip(),
        "tag_commit": git("rev-parse", f"{TAG}^{{commit}}").stdout.strip(),
    }
    print("Conditions:", {k: v for k, v in conditions.items() if k != "ollama_show"})
    if not dry and conditions["ram_available_mb_at_start"] < MIN_FREE_MB:
        sys.exit(f"REFUSED: only {conditions['ram_available_mb_at_start']} MB of RAM is free, need {MIN_FREE_MB}. "
                 f"Reboot and close everything. Largest processes now: {', '.join(biggest_processes())}")

    sampler = hwmon.Sampler(hw_path)
    sampler.start()
    try:
        t0 = time.perf_counter()
        first = s.chat(s.build_messages("Count all sales."))       # not a test question; loads the model
        cold = round(time.perf_counter() - t0, 2)
        print(f"Cold load + first reply: {cold}s" + ("  (TIMED OUT)" if first == "" else ""))
        dev_tests = DEV[:5] if dry else DEV
        dev_records = ev.evaluate(dev_tests, retries=0, verbose=False)
        held_records = [] if dry else ev.evaluate(HELDOUT_NEW_TESTS, retries=0, verbose=False)
    finally:
        sampler.stop()
    ps_after = hwmon.run_text(["ollama", "ps"])
    if ps_after is not None:
        subprocess.run(["ollama", "stop", model], capture_output=True)

    flagged = flagged_questions()
    by_q = {t["q"]: t for t in [*DEV, *HELDOUT_NEW_TESTS]}
    held_primary = [r for r in held_records if r["q"] not in flagged]
    held_overlap = [r for r in held_records if r["q"] in flagged]
    hardware = hwmon.summarize(hw_path)
    result = {"model": model, "output_mode": mode, "prompt_id": s.PROMPT_ID, "prompt_hash": ev.prompt_hash(),
              "ollama_version": ev.ollama_version(), "dry_run": dry, "cold_load_seconds": cold,
              "timeouts": timeouts, "conditions": conditions, "ollama_ps_after": ps_after, "hardware": hardware,
              "flagged_questions": sorted(flagged), "concept_overlap_questions": sorted(CONCEPT_OVERLAP),
              "dev_records": dev_records, "heldout_records": held_records}
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(f"\n=========== {model}  output={mode}  ollama {result['ollama_version']} ===========")
    describe("development", dev_records, by_q)
    if held_records:
        describe("held-out primary", held_primary, by_q)
        describe("held-out template overlap", held_overlap, by_q)
        new_concept = [r for r in held_primary if not by_q[r["q"]]["gold"] and by_q[r["q"]].get("kind") == "unanswerable"
                       and r["q"] not in CONCEPT_OVERLAP]
        seen_concept = [r for r in held_primary if r["q"] in CONCEPT_OVERLAP]
        print(f"unanswerable, new concept: passed {sum(r['ok'] for r in new_concept)}/{len(new_concept)}   "
              f"concept also in dev: passed {sum(r['ok'] for r in seen_concept)}/{len(seen_concept)}")
    print(f"cold load {cold}s, timeouts {len(timeouts)}")
    print("hardware:", json.dumps(hardware))
    print("saved:", out_path, "and", hw_path.name)