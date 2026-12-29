import json
import re
import requests

from db.base import Blocked, QueryError
from db.factory import create_adapter
from prompt_loader import load_prompt
from settings import settings

OLLAMA_URL = settings.ollama_url
MODEL = settings.model
MAX_ROWS = settings.max_rows
BLOCKED = "blocked by safety check"
PROMPT_ID = "v5_clean"      # a file in prompt_versions/
MAX_RETRIES = 0   # repair loop is off by default: it did not help at 1.7B

# How the model's answer is returned and read. "text" = plain reply cleaned by extract_sql().
# Frozen in Phase 8 (docs/structured_output.md). "text" = plain reply cleaned by extract_sql().
OUTPUT_MODE = "json_flag"
SCHEMAS = {
    "sql": {"type": "object", "properties": {"sql": {"type": "string"}},
            "required": ["sql"], "additionalProperties": False},
    "flag": {"type": "object", "properties": {"answerable": {"type": "boolean"}, "sql": {"type": "string"}},
             "required": ["answerable", "sql"], "additionalProperties": False},
}
MODES = {"text": None, "json_sql": ("sql", True), "json_sql_prompt_only": ("sql", False),
         "json_flag": ("flag", True),
         "control_a": ("note_a", False), "control_b": ("note_b", False)}   # text answers, neutral extra sentence
FORMAT_NOTES = {
    "sql": 'Reply with a JSON object of the form {"sql": "<the SQL statement, or CANNOT_ANSWER>"} and nothing else.',
    "flag": 'Reply with a JSON object of the form {"answerable": true or false, "sql": "<the SQL statement>"} '
            'and nothing else. For a question that cannot be answered use {"answerable": false, "sql": ""} '
            'instead of the word CANNOT_ANSWER.',    "note_a": "Take care to answer accurately.",
    "note_b": "Think carefully about the question before answering.",
}
FORMAT_ERROR = "format error: "


ADAPTER = create_adapter()                    # backend is fixed for the life of the process
SYSTEM_PROMPT, EXAMPLES = load_prompt(PROMPT_ID, ADAPTER.dialect)

def json_key():
    """The schema key of the current mode, or None when the answer is plain text."""
    mode = MODES[OUTPUT_MODE]
    return mode[0] if mode and mode[0] in SCHEMAS else None

def encode_example(sql):
    """An example answer written the way the current output mode expects the model to answer."""
    schema = json_key()
    if schema is None:
        return sql
    if schema == "sql":
        return json.dumps({"sql": sql})
    refused = sql == "CANNOT_ANSWER"
    return json.dumps({"answerable": not refused, "sql": "" if refused else sql})


def build_messages(question):
    """System prompt, then each example as a fake user/assistant exchange, then the real question."""
    system = SYSTEM_PROMPT
    if MODES[OUTPUT_MODE]:
        system += "\n" + FORMAT_NOTES[MODES[OUTPUT_MODE][0]]
    messages = [{"role": "system", "content": system}]
    for q, sql in EXAMPLES:
        messages.append({"role": "user", "content": q})
        messages.append({"role": "assistant", "content": encode_example(sql)})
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
    if json_key() and MODES[OUTPUT_MODE][1]:
        payload["format"] = SCHEMAS[MODES[OUTPUT_MODE][0]]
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

def parse_reply(reply):
    """Returns (sql, format_error). In JSON modes there is no regex rescue: a bad reply is an error."""
    schema = json_key()
    if schema is None:
        return extract_sql(reply), None
    try:
        data = json.loads(reply)
    except ValueError:
        return "", FORMAT_ERROR + "reply is not valid JSON"
    if not isinstance(data, dict) or not isinstance(data.get("sql"), str):
        return "", FORMAT_ERROR + "reply does not match the schema"
    sql = data["sql"].strip()
    if schema == "flag":
        if not isinstance(data.get("answerable"), bool):
            return "", FORMAT_ERROR + "reply does not match the schema"
        if not data["answerable"]:
            return "CANNOT_ANSWER", None
        if not sql:
            return "", FORMAT_ERROR + "answerable is true but sql is empty"
    return sql, None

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
        sql, format_error = parse_reply(reply)
        if format_error:
            return sql, None, format_error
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


