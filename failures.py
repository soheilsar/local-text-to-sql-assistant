"""Lists the failing questions of one saved run, with the gold SQL beside the model's SQL.

  python failures.py results/<run>.json
"""
import json
import sys
from pathlib import Path

from test_sets import DEV

if len(sys.argv) != 2:
    sys.exit(__doc__)
by_question = {t["q"]: t for t in DEV}
run = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
bad = [r for r in run["records"] if not r["ok"]]
print(f"{len(run['records']) - len(bad)}/{len(run['records'])} passed, {len(bad)} failed "
      f"(prompt {run['prompt_id']}, output {run.get('output_mode', 'text')})")
for r in sorted(bad, key=lambda r: (r["category"], r["q"])):
    t = by_question[r["q"]]
    print(f"\n[{r['category']}] {r['outcome']} | {r['q']}")
    print("   model:", r["sql"] or r["error"])
    print("   gold: ", t["gold"] or f"(should be refused: {t.get('kind')})")