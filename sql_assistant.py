import re
import requests

from db.base import Blocked, QueryError
from db.factory import create_adapter

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3:1.7b"
MAX_ROWS = 50
BLOCKED = "blocked by safety check"
MAX_RETRIES = 0   # repair loop is off by default: it did not help at 1.7B

SCHEMA = """
View employee_sales: one row per sale.
  columns: employee_id, employee_name, department, product, amount, sale_date
  amount is the sale value; sale_date format is YYYY-MM-DD
View employees_list: one row per employee. Names and departments only; it has NO sales data (no amount, product or sale_date).
  columns: employee_id, employee_name, department
"""

def build_system_prompt(dialect):
    """Everything dialect-specific comes from the Dialect. Current prompt = "v5_clean" in prompts.py."""
    return f"""You are a SQL assistant for a {dialect.name} database.
Convert the user's question into exactly one {dialect.name} SELECT statement.

{SCHEMA}
Rules:
- Query ONLY the views employee_sales and employees_list. Never use any other table.
- To list employees when no sales figures are needed, use employees_list.
- For anything involving sales, amounts, products or dates, use employee_sales.
- Return ONLY the SQL statement. No explanation, no markdown, no comments.
- When listing employees, always include both employee_id and employee_name.
- Questions that start with "How many" use COUNT(*), even if they also contain the word "total". Questions about money, revenue or amounts use SUM(amount).
- Use {dialect.limit_word} when the user asks for a top N.
- If the question asks for the single highest, lowest or best item (for example "which department has the most sales"), return only that row using {dialect.limit_word} 1. If the question gives a number N, use {dialect.limit_word} N.
- If the question needs information that is not in the columns above, or asks to change data, or asks about tables or the database itself rather than the two views, reply with exactly the single word CANNOT_ANSWER and nothing else.
- When the question asks for a value per, for each or in each group, SELECT the group column first, then the aggregate, and GROUP BY the group column.
- Filter a month, quarter or date range with sale_date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD' (first and last day). To group or answer by month use {dialect.month_expr('sale_date')}.
"""


# Few-shot examples: (question, sql) pairs. Never reuse a test question here (check_tests.py verifies it).
# Do not put a date range in an example: the 1.7B model copied one into unrelated answers.
def build_examples(dialect):
    return [
        ("Which 3 products have the highest total sales amount?",
         dialect.limit("SELECT product, SUM(amount) AS total_sales FROM employee_sales "
         "GROUP BY product ORDER BY total_sales DESC", 3)),
        ("Show Laptop sales above 1500 in March 2026",
         "SELECT employee_name, amount, sale_date FROM employee_sales "
         "WHERE product = 'Laptop' AND amount > 1500 "
         "AND sale_date BETWEEN '2026-03-01' AND '2026-03-31' ORDER BY sale_date"),
        ("How many sales did the Online department make?",
         "SELECT COUNT(*) AS sale_count FROM employee_sales WHERE department = 'Online'"),
        ("For Tablet sales, which seller has the highest average amount? Give their id and name.",
         dialect.limit("SELECT employee_id, employee_name FROM employee_sales WHERE product = 'Tablet' "
         "GROUP BY employee_id, employee_name ORDER BY AVG(amount) DESC", 1)),
        ("Rank the Online staff by their biggest single sale",
         "SELECT employee_id, employee_name, MAX(amount) AS biggest_sale FROM employee_sales WHERE department = 'Online' "
         "GROUP BY employee_id, employee_name ORDER BY biggest_sale DESC"),
        ("Which employees have a bonus above 1000?", "CANNOT_ANSWER"),
        ("For every product, when was its latest sale?",
         "SELECT product, MAX(sale_date) AS latest_sale FROM employee_sales GROUP BY product"),
    ]


ADAPTER = create_adapter()                    # backend is fixed for the life of the process
SYSTEM_PROMPT = build_system_prompt(ADAPTER.dialect)
EXAMPLES = build_examples(ADAPTER.dialect)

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


