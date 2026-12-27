"""How often did extract_sql() change a raw model reply? (plain-text runs only)

  python extraction_check.py results/compare_qwen3-1.7b_text.json
"""
import json
import sys
from pathlib import Path

if len(sys.argv) != 2:
    sys.exit(__doc__)
run = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if run["output_mode"] != "text":
    sys.exit("This check only makes sense for a plain-text run.")
for name, key in (("development", "dev_records"), ("held-out", "heldout_records")):
    records = run[key]
    changed = [r for r in records if r["raw_replies"][-1].strip() != r["sql"]]
    print(f"{name}: extract_sql changed {len(changed)} of {len(records)} replies")
    for r in changed:
        print("   raw:", repr(r["raw_replies"][-1][:200]))