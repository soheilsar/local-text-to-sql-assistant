import re
import requests

from db.base import Blocked, QueryError
from db.factory import create_adapter
from prompt_loader import load_prompt

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3:1.7b"
MAX_ROWS = 50
BLOCKED = "blocked by safety check"
PROMPT_ID = "v5_clean"      # a file in prompt_versions/
MAX_RETRIES = 0   # repair loop is off by default: it did not help at 1.7B



ADAPTER = create_adapter()                    # backend is fixed for the life of the process
SYSTEM_PROMPT, EXAMPLES = load_prompt(PROMPT_ID, ADAPTER.dialect)

def build_messages(question):
    """System prompt, then each example as a fake user/assistant exchange, then the real question."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for q, sql in EXAMPLES:
        messages.append({"role": "user", "content": q})
        messages.append({"role": "assistant", "content": sql})
    messages.append({"role": "user", "content": question})
    return messages


def chat(messages):
    """Send a message list to Ollama and return the reply text."""
    payload = {
        "model": MODEL,
        "messages": messages,
        "think": False,
        "stream": False,
        "options": {"temperature": 0, "seed" : 42},
    }
    r = requests.post(OLLAMA_URL, json=payload, timeout=120)
    r.raise_for_status()
    return r.json()["message"]["content"]


def extract_sql(text):
    """Remove <think> blocks and markdown fences, keep only the SQL."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if m:
        text = m.group(1)
    return text.strip()


def is_safe(sql):
    """First safety layer: one SELECT statement, no write keywords."""
    s = sql.strip().rstrip(";").strip()
    if not s.lower().startswith("select"):
        return False
    if ";" in s:                      # a second statement hiding after the first
        return False
    if re.search(r"\b(insert|update|delete|drop|alter|attach|pragma|create|replace)\b", s, re.IGNORECASE):
        return False
    return True

def run_query(sql):
    """Second (real) safety layer, owned by the adapter. Returns (columns, rows)."""
    return ADAPTER.run_query(sql, MAX_ROWS)

def generate_and_run(question, retries=MAX_RETRIES, raw_replies=None):
    """Returns (sql, result, error). result is (columns, rows) or None.
    If raw_replies is a list, every unprocessed model reply is appended to it."""
    messages = build_messages(question)
    for attempt in range(retries + 1):
        reply = chat(messages)
        if raw_replies is not None:
            raw_replies.append(reply)
        sql = extract_sql(reply)
        if sql.upper().startswith("CANNOT_ANSWER"):      # the model refused (Phase 5 refusal rule)
            return sql, None, "the question cannot be answered from the available data"
        if not is_safe(sql):
            return sql, None, BLOCKED      # final: never retried
        try:
            return sql, run_query(sql), None
        except Blocked:
            return sql, None, BLOCKED      # final: never retried
        except QueryError as e:
            if attempt == retries:
                return sql, None, str(e)
            messages.append({"role": "assistant", "content": sql})
            messages.append({"role": "user", "content":
                f"That SQL failed with this error: {e}. "
                f"Return a corrected {ADAPTER.dialect.name} SELECT statement only."})
            
def main():
    print("Type a question, or press Enter to quit.")
    while True:
        question = input("\nAsk: ").strip()
        if not question:
            break
        sql, result, error = generate_and_run(question)
        print("SQL:", sql)
        if result is None:
            print("Could not answer:", error)
            continue
        cols, rows = result
        print(cols)
        for row in rows:
            print(row)

        


if __name__ == "__main__":
    main()


