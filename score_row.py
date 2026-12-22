"""Prints one line for results/prompt_scores.csv from a saved run file.

  python score_row.py results/<run>.json "note"              development run
  python score_row.py results/<run>.json "note" --heldout    held-out run (only for a frozen version)
  add --append to also add the line to results/prompt_scores.csv
"""
import json
import sys
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(args) != 2:
    sys.exit(__doc__)
path, note = args
run = json.loads(Path(path).read_text(encoding="utf-8"))
passed, total = sum(r["ok"] for r in run["records"]), len(run["records"])
mode = run.get("output_mode", "text")
dev, held = ("", ""), ("", "")
if "--heldout" in sys.argv:
    held = (passed, total)
else:
    dev = (passed, total)
fields = [run["prompt_id"], run["prompt_hash"], run["model"], "regex" if mode == "text" else mode,
          dev[0], dev[1], held[0], held[1], run["ollama_version"], path.replace("\\", "/"), note]
line = ",".join(str(f) if "," not in str(f) else f'"{f}"' for f in fields)
print(line)
if "--append" in sys.argv:
    csv_path = Path(__file__).resolve().parent / "results" / "prompt_scores.csv"
    text = csv_path.read_text(encoding="utf-8")
    csv_path.write_text(text + ("" if text.endswith("\n") else "\n") + line + "\n", encoding="utf-8")
    print("appended to", csv_path)