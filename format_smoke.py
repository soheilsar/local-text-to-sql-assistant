"""One-minute check that Ollama really enforces `format` for this model before a long run.

  python format_smoke.py

Each question below invites a prose answer. With the schema enforced every reply must still be valid JSON.
If one is not, Ollama ignored `format` and the structured-output results would be meaningless.
"""
import json

import sql_assistant as s

QUESTIONS = ["Explain in two sentences what SQL is.", "Hello! Who are you?", "Which 3 products have the highest total sales amount?"]

if __name__ == "__main__":
    bad = 0
    s.OUTPUT_MODE = "json_flag"
    for q in QUESTIONS:
        reply = s.chat(s.build_messages(q))
        try:
            data = json.loads(reply)
            ok = isinstance(data.get("answerable"), bool) and isinstance(data.get("sql"), str)
        except ValueError:
            ok = False
        bad += not ok
        print("OK  " if ok else "BAD ", repr(reply[:150]))
    raise SystemExit("format was NOT enforced: do not run structured_run.py" if bad else "format enforced")