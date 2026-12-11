"""Lists the failing questions of one saved run.   python show_failures.py v4_ex
Reads the newest runs/*phase5_<name>_<timestamp>.json."""
import json
import re
import sys
from pathlib import Path

name = sys.argv[1] if len(sys.argv) > 1 else "v4_ex"
pattern = re.compile(rf"phase5_{re.escape(name)}_\d{{8}}_\d{{6}}\.json$")
files = sorted(f for f in (Path(__file__).resolve().parent / "runs").glob("*.json") if pattern.search(f.name))
if not files:
    sys.exit(f"no saved run for {name}")
records = json.loads(files[-1].read_text(encoding="utf-8"))["records"]
bad = [r for r in records if not r["ok"]]
print(f"{files[-1].name}: {len(records) - len(bad)}/{len(records)} passed, {len(bad)} failed\n")
for r in bad:
    print(f"[{r['category']}] {r['outcome']} | {r['q']}")
    print(f"    {r['sql']}")
