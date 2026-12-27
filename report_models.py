"""Builds the model-comparison tables from two compare_models.py results.

  python report_models.py results/compare_qwen3-1.7b_json_flag.json results/compare_qwen3-4b_json_flag.json --out=docs/model_comparison_tables.md
"""
import json
import re
import sys
from pathlib import Path

from heldout_new_tests import HELDOUT_NEW_TESTS
from stats_util import sign_test_p, time_stats, wilson
from test_sets import DEV

args = [a for a in sys.argv[1:] if not a.startswith("--")]
out = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--out=")), None)
if len(args) != 2:
    sys.exit(__doc__)
A, B = (json.loads(Path(p).read_text(encoding="utf-8")) for p in args)
la = A["model"] if A["model"] != B["model"] else f"{A['model']} ({A['output_mode']})"
lb = B["model"] if A["model"] != B["model"] else f"{B['model']} ({B['output_mode']})"
flagged, overlap = set(A["flagged_questions"]), set(A["concept_overlap_questions"])
tests = {t["q"]: t for t in [*DEV, *HELDOUT_NEW_TESTS]}


def groups(run):
    held = run["heldout_records"]
    primary = [r for r in held if r["q"] not in flagged]
    return {"development (117)": run["dev_records"],
            "held-out primary": primary,
            "held-out primary, answerable only": [r for r in primary if tests[r["q"]]["gold"]],
            "held-out primary, refusals only": [r for r in primary if not tests[r["q"]]["gold"]],
            "held-out, development-like templates": [r for r in held if r["q"] in flagged]}


def cell(records):
    passed = sum(r["ok"] for r in records)
    lo, hi = wilson(passed, len(records))
    return f"{passed}/{len(records)} ({100 * passed / len(records):.0f}%, {100 * lo:.0f}-{100 * hi:.0f}%)"


ga, gb = groups(A), groups(B)
lines = [f"# Model comparison: {la} vs {lb}", "",
         f"Output mode {A['output_mode']} / {B['output_mode']}; prompt {A['prompt_id']} "
         f"(hash {A['prompt_hash']} / {B['prompt_hash']}); Ollama {A['ollama_version']} / {B['ollama_version']}. "
         "Intervals are 95% Wilson.", "",
         "## Accuracy", "",
         f"| Set | {la} | {lb} | {lb} fixed | {lb} broke | sign test p |",
         "|---|---|---|---|---|---|"]
for name in ga:
    if not ga[name]:
        continue
    ra, rb = ({r["q"]: r["ok"] for r in g[name]} for g in (ga, gb))
    fixed = sum(rb[q] and not ra[q] for q in ra)
    broke = sum(ra[q] and not rb[q] for q in ra)
    lines.append(f"| {name} | {cell(ga[name])} | {cell(gb[name])} | {fixed} | {broke} | {sign_test_p(broke, fixed):.2f} |")

lines += ["", "## Refusals on the held-out primary set", "", f"| | {la} | {lb} |", "|---|---|---|"]
ref_a, ref_b = ga["held-out primary, refusals only"], gb["held-out primary, refusals only"]
n = len(ref_a)
lines.append(f"| refused by the model | {sum(r['outcome'] == 'REFUSED_BY_MODEL' for r in ref_a)}/{n} | "
             f"{sum(r['outcome'] == 'REFUSED_BY_MODEL' for r in ref_b)}/{n} |")
lines.append(f"| passed (refused, or blocked by the safety check) | {sum(r['ok'] for r in ref_a)}/{n} | {sum(r['ok'] for r in ref_b)}/{n} |")
for label, pick in (("unanswerable, concept also in dev", lambda q: q in overlap),
                    ("unanswerable, new concept", lambda q: tests[q].get("kind") == "unanswerable" and q not in overlap)):
    sel = [q for q in (r["q"] for r in ref_a) if pick(q)]
    pa = sum(r["ok"] for r in ref_a if r["q"] in sel)
    pb = sum(r["ok"] for r in ref_b if r["q"] in sel)
    lines.append(f"| {label}: passed | {pa}/{len(sel)} | {pb}/{len(sel)} |")

lines += ["", "## Time", "", f"| | {la} | {lb} |", "|---|---|---|",
          f"| cold load + first reply (s) | {A['cold_load_seconds']} | {B['cold_load_seconds']} |"]
for name, key in (("development", "dev_records"), ("held-out", "heldout_records")):
    ta, tb = (time_stats([r["seconds"] for r in X[key]]) for X in (A, B))
    for stat in ("mean", "median", "p95", "max"):
        lines.append(f"| {name} s/question, {stat} | {ta[stat]:.1f} | {tb[stat]:.1f} |")
lines.append(f"| timeouts (120 s limit) | {len(A['timeouts'])} | {len(B['timeouts'])} |")

hw = lambda X: X["hardware"]

def field(text, name):
    m = re.search(rf"^\s*{name}\s+(\S+)", text or "", re.M)
    return m.group(1) if m else "?"

rows = [("model parameters", lambda X: field(X["conditions"]["ollama_show"], "parameters")),
        ("quantization", lambda X: field(X["conditions"]["ollama_show"], "quantization")),
        ("RAM total (MB)", lambda X: X["conditions"]["ram_total_mb"]),
        ("RAM available at start (MB)", lambda X: X["conditions"]["ram_available_mb_at_start"]),
        ("minimum RAM available (MB)", lambda X: hw(X)["min_ram_available_mb"]),
        ("maximum RAM used (%)", lambda X: hw(X)["max_ram_percent"]),
        ("maximum swap / pagefile used (MB)", lambda X: hw(X)["max_swap_used_mb"]),
        ("swap growth during the run (MB)", lambda X: hw(X)["swap_growth_mb"]),
        ("maximum GPU memory used / total (MB)", lambda X: f"{hw(X)['max_gpu_mem_used_mb']} / {hw(X)['gpu_mem_total_mb']}"),
        ("mean / maximum GPU utilisation (%)", lambda X: f"{hw(X)['mean_gpu_util_percent']} / {hw(X)['max_gpu_util_percent']}"),
        ("maximum GPU temperature (C)", lambda X: hw(X)["max_gpu_temp_c"]),
        ("`ollama ps` processor split seen", lambda X: ", ".join(hw(X)["ollama_processor_seen"]) or "-"),
        ("on AC power", lambda X: X["conditions"]["on_ac_power"])]
lines += ["", "## Hardware during the run (sampled every 3 s)", "", f"| | {la} | {lb} |", "|---|---|---|"]
lines += [f"| {label} | {get(A)} | {get(B)} |" for label, get in rows]
lines += ["", "## Reading these numbers", "",
          "- The prompt was tuned on qwen3:1.7b only, so the comparison favours the 1.7B model.",
          "- One deterministic run per model and set; the intervals show how little a few questions can separate.",
          "- Held-out primary excludes development-like templates by construction, so it is harder than development.",
          "- Ollama's own memory could not be read per process on this system, so memory is reported system-wide; GPU utilisation is a coarse 3-second snapshot."]
text = "\n".join(lines) + "\n"
if out:
    Path(out).write_text(text, encoding="utf-8")
    print("written", out)
else:
    print(text)