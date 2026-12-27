"""Compares two saved runs of the same questions. No model needed.

  python compare_runs.py <old.json> <new.json>
"""
import json
import sys
from pathlib import Path

if len(sys.argv) != 3:
    sys.exit(__doc__)

def load(spec):
    """A run file, or several joined with + (their records are concatenated)."""
    runs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in spec.split("+")]
    merged = dict(runs[0])
    merged["records"] = [r for run in runs for r in (run["dev_records"] if "dev_records" in run else run["records"])]
    return merged


a, b = load(sys.argv[1]), load(sys.argv[2])

ra, rb = a["records"], b["records"]
if [r["q"] for r in ra] != [r["q"] for r in rb]:
    sys.exit("The two runs do not contain the same questions in the same order.")

for label, run in (("old", a), ("new", b)):
    print(f"{label}: {sum(r['ok'] for r in run['records'])}/{len(run['records'])}  model={run['model']}  "
          f"prompt={run.get('prompt_hash', '?')}  output={run.get('output_mode', 'text')}  "
          f"ollama={run.get('ollama_version', '?')}")
print("different SQL:", sum(x["sql"] != y["sql"] for x, y in zip(ra, rb)))
for x, y in zip(ra, rb):
    if x["ok"] != y["ok"]:
        print("FIXED:" if y["ok"] else "BROKE:", y["q"])

if b.get("output_mode", "text") == "text" and all("raw_replies" in r for r in rb):
    changed = [r for r in rb if r["raw_replies"][-1].strip() != r["sql"]]
    print(f"new run, replies changed by extract_sql: {len(changed)}/{len(rb)}")
    for r in changed:
        print("  ", repr(r["raw_replies"][-1]))