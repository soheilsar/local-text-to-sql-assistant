"""Shows what each saved run answered for questions containing some text.

  python show_question.py "on or after" results/a.json results/b.json ...
"""
import json
import sys
from pathlib import Path

if len(sys.argv) < 3:
    sys.exit(__doc__)
needle = sys.argv[1].lower()
for path in sys.argv[2:]:
    run = json.loads(Path(path).read_text(encoding="utf-8"))
    print(f"\n=== {Path(path).name}  (output={run.get('output_mode', 'text')})")
    for r in run["records"]:
        if needle in r["q"].lower():
            print(f"{'PASS' if r['ok'] else 'FAIL'} {r['outcome']} | {r['q']}")
            print("   raw:", " || ".join(x.replace("\n", "\\n") for x in r.get("raw_replies", [])))
            print("   sql:", r["sql"])