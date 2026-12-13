import re
import sqlite3
import requests
from pathlib import Path

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3:1.7b"
DB_PATH = Path(__file__).resolve().parent / "company.db"
MAX_ROWS = 50
ALLOWED = ("employee_sales", "employees_list")
BLOCKED = "blocked by safety check"
MAX_RETRIES = 0   # repair loop is off by default: it did not help at 1.7B

SCHEMA = """
View employee_sales: one row per sale.
  columns: employee_id, employee_name, department, product, amount, sale_date
  amount is the sale value; sale_date format is YYYY-MM-DD
View employees_list: one row per employee. Names and departments only; it has NO sales data (no amount, product or sale_date).
  columns: employee_id, employee_name, department
"""

# Note the leading f: without it, {SCHEMA} is sent to the model as literal text.
# Phase 5 prompt = "v4_ex" in prompts.py (the old Phase 1-4 prompt is "v0" there).
SYSTEM_PROMPT = f"""You are a SQL assistant for a SQLite database.
Convert the user's question into exactly one SQLite SELECT statement.

{SCHEMA}
Rules:
- Query ONLY the views employee_sales and employees_list. Never use any other table.
- To list employees when no sales figures are needed, use employees_list.
- For anything involving sales, amounts, products or dates, use employee_sales.
- Return ONLY the SQL statement. No explanation, no markdown, no comments.
- When listing employees, always include both employee_id and employee_name.
- Questions that start with "How many" use COUNT(*), even if they also contain the word "total". Questions about money, revenue or amounts use SUM(amount).
- Use LIMIT when the user asks for a top N.
- If the question asks for the single highest, lowest or best item (for example "which department has the most sales"), return only that row using LIMIT 1. If the question gives a number N, use LIMIT N.
- If the question needs information that is not in the columns above, or asks to change data, or asks about tables or the database itself rather than the two views, reply with exactly the single word CANNOT_ANSWER and nothing else.
- When the question asks for a value per, for each or in each group, SELECT the group column first, then the aggregate, and GROUP BY the group column.
- Filter a month, quarter or date range with sale_date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD' (first and last day). To group or answer by month use strftime('%Y-%m', sale_date).
"""

# Few-shot examples: (question, sql) pairs. Never reuse a test question here (check_tests.py verifies it).
# Do not put a date range in an example: the 1.7B model copied one into unrelated answers.
EXAMPLES = [
    ("Which 3 products have the highest total sales amount?",
     "SELECT product, SUM(amount) AS total_sales FROM employee_sales "
     "GROUP BY product ORDER BY total_sales DESC LIMIT 3"),
    ("Show Laptop sales above 1500 in March 2026",
     "SELECT employee_name, amount, sale_date FROM employee_sales "
     "WHERE product = 'Laptop' AND amount > 1500 "
     "AND sale_date BETWEEN '2026-03-01' AND '2026-03-31' ORDER BY sale_date"),
    ("How many sales did the Online department make?",
     "SELECT COUNT(*) AS sale_count FROM employee_sales WHERE department = 'Online'"),
    ("List the id and name of the 2 Retail employees with the lowest total sales amount",
     "SELECT employee_id, employee_name FROM employee_sales WHERE department = 'Retail' "
     "GROUP BY employee_id, employee_name ORDER BY SUM(amount) ASC LIMIT 2"),
    ("Which employee made the most Monitor sales by number? Show name and count.",
     "SELECT employee_name, COUNT(*) AS sale_count FROM employee_sales WHERE product = 'Monitor' "
     "GROUP BY employee_id, employee_name ORDER BY sale_count DESC LIMIT 1"),
    ("Which employees have a bonus above 1000?", "CANNOT_ANSWER"),
    ("What is the total sales amount for each product sold by the Online department?",
     "SELECT product, SUM(amount) AS total_sales FROM employee_sales WHERE department = 'Online' GROUP BY product"),
]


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


class Blocked(sqlite3.Error):
    """The query tried to do something other than read the two views."""


def open_views_only():
    """An in-memory database that holds only a copy of the two views.
    The base tables do not exist here, and company.db is detached before the model's SQL runs.
    Copying on every query is fine for this small database, not for a large one."""
    conn = sqlite3.connect(":memory:", uri=True)
    conn.execute("ATTACH DATABASE ? AS source", (f"{DB_PATH.as_uri()}?mode=ro",))
    for view in ALLOWED:
        conn.execute(f"CREATE TABLE {view} AS SELECT * FROM source.{view}")
    conn.commit()
    conn.execute("DETACH DATABASE source")
    return conn


def run_query(sql):
    """Second (real) safety layer. Returns (columns, rows)."""
    conn = open_views_only()
    denied = []

    def authorize(action, table, *_):
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ and table in ALLOWED:
            return sqlite3.SQLITE_OK
        denied.append(table)
        return sqlite3.SQLITE_DENY

    try:
        conn.set_authorizer(authorize)
        try:
            cur = conn.execute(sql)
            cols = [d[0] for d in cur.description]
            rows = cur.fetchmany(MAX_ROWS)
        except sqlite3.Error as e:
            if denied:
                raise Blocked(str(e)) from e
            raise
        return cols, rows
    finally:
        conn.close()


def generate_and_run(question, retries=MAX_RETRIES):
    """Returns (sql, result, error). result is (columns, rows) or None."""
    messages = build_messages(question)
    for attempt in range(retries + 1):
        sql = extract_sql(chat(messages))
        if sql.upper().startswith("CANNOT_ANSWER"):      # the model refused (Phase 5 refusal rule)
            return sql, None, "the question cannot be answered from the available data"
        if not is_safe(sql):
            return sql, None, BLOCKED      # final: never retried
        try:
            return sql, run_query(sql), None
        except Blocked:
            return sql, None, BLOCKED      # final: never retried
        except sqlite3.Error as e:
            if attempt == retries:
                return sql, None, str(e)
            messages.append({"role": "assistant", "content": sql})
            messages.append({"role": "user", "content":
                f"That SQL failed with this error: {e}. "
                "Return a corrected SQLite SELECT statement only."})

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


