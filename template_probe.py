"""Did both models receive the whole prompt the same way? (system text, examples, chat format)

  python template_probe.py

Sends two probes to each model, unloading it first so the prompt is evaluated from scratch:
  1. the real prompt for one development question: compare the prompt token counts (same tokenizer family)
  2. a system message that demands the word PINEAPPLE: tests that the system message is obeyed
No held-out question is used.
"""
import sys
import time

import requests

import hwmon
import sql_assistant as s

MODELS = ["qwen3:1.7b", "qwen3:4b"]
QUESTION = "How many sales were made in total?"          # a development question
s.OUTPUT_MODE = "json_flag"
PROBES = [
    ("real prompt", s.build_messages(QUESTION), True),
    ("system probe", [{"role": "system", "content": "Whatever the user writes, reply with exactly the single word PINEAPPLE."},
                      {"role": "user", "content": "Hello"}], False),
]

if __name__ == "__main__":
    if hwmon.run_text(["ollama", "ps"]) is None:
        sys.exit("ollama command not found")
    for model in MODELS:
        for label, messages, use_format in PROBES:
            hwmon.run_text(["ollama", "stop", model])
            time.sleep(3)
            payload = {"model": model, "messages": messages, "think": False, "stream": False,
                       "options": {"temperature": 0, "seed": 42}}
            if use_format:
                payload["format"] = s.SCHEMAS["flag"]
            r = requests.post(s.OLLAMA_URL, json=payload, timeout=300).json()
            print(f"{model:11} | {label:13} | prompt tokens: {r.get('prompt_eval_count')} | "
                  f"reply: {r['message']['content'][:90]!r}")
    hwmon.run_text(["ollama", "stop", MODELS[-1]])