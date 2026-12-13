"""Phase 5 prompt variants. Each step adds ONE kind of change, so the flips between neighbouring variants
say what that change did (single flips are noise: the run-to-run noise is about +-2 questions).

  v0   the Phase 1-4 prompt, frozen below as literal text
  v1   routing: schema paragraph on ranking employees + 2 ranking examples
  v2   v1 + CANNOT_ANSWER rule and one refusal example
  v3   v2 + grouping rule, date rule and a dated grouping example
  ABLATIONS  v3 with one lever removed (a_schema, a_examples, a_rules) and two controls (v0_fmt, v3_again)
  ROUND2     v4 = a_schema, v4_ex = v4 with an undated grouping example, v4_order = v4_ex with ranking examples last

v4_ex is the prompt that is now live in sql_assistant.py (tests/phase5 check: see the assert in the Phase 5 note).
Few-shot questions must never equal a test question (check_tests.py verifies this).
"""

# The Phase 1-4 prompt, frozen here as literal text so v0 stays reproducible after sql_assistant.py changed.
BASE_SCHEMA = """
View employee_sales: one row per sale.
  columns: employee_id, employee_name, department, product, amount, sale_date
  amount is the sale value; sale_date format is YYYY-MM-DD
View employees_list: one row per employee. Names and departments only; it has NO sales data (no amount, product or sale_date).
  columns: employee_id, employee_name, department
"""
_BASE_RULES = [
    "- Query ONLY the views employee_sales and employees_list. Never use any other table.",
    "- To list employees when no sales figures are needed, use employees_list.",
    "- For anything involving sales, amounts, products or dates, use employee_sales.",
    "- Return ONLY the SQL statement. No explanation, no markdown, no comments.",
    "- When listing employees, always include both employee_id and employee_name.",
    '- Questions that start with "How many" use COUNT(*), even if they also contain the word "total". Questions about money, revenue or amounts use SUM(amount).',
    "- Use LIMIT when the user asks for a top N.",
    '- If the question asks for the single highest, lowest or best item (for example "which department has the most sales"), return only that row using LIMIT 1. If the question gives a number N, use LIMIT N.',
]
_BASE_EXAMPLES = [
    ("Which 3 products have the highest total sales amount?",
     "SELECT product, SUM(amount) AS total_sales FROM employee_sales "
     "GROUP BY product ORDER BY total_sales DESC LIMIT 3"),
    ("Show Laptop sales above 1500 in March 2026",
     "SELECT employee_name, amount, sale_date FROM employee_sales "
     "WHERE product = 'Laptop' AND amount > 1500 "
     "AND sale_date BETWEEN '2026-03-01' AND '2026-03-31' ORDER BY sale_date"),
    ("How many sales did the Online department make?",
     "SELECT COUNT(*) AS sale_count FROM employee_sales WHERE department = 'Online'"),
]
V0_PROMPT = ("You are a SQL assistant for a SQLite database.\n"
             "Convert the user's question into exactly one SQLite SELECT statement.\n\n"
             f"{BASE_SCHEMA}\n\nRules:\n" + "\n".join(_BASE_RULES) + "\n")


class s:      # tiny stand-in so the variant definitions below read the same as before
    SCHEMA = BASE_SCHEMA
    SYSTEM_PROMPT = V0_PROMPT
    EXAMPLES = _BASE_EXAMPLES

HEAD = ("You are a SQL assistant for a SQLite database.\n"
        "Convert the user's question into exactly one SQLite SELECT statement.\n")


SCHEMA_V1 = """
View employee_sales: one row per sale. Every row carries the employee, so use it for anything about what employees sold.
  columns: employee_id, employee_name, department, product, amount, sale_date
  amount is the sale value; sale_date format is YYYY-MM-DD
View employees_list: one row per employee. Names and departments only; it has NO sales data (no amount, product or sale_date).
  columns: employee_id, employee_name, department
Ranking, comparing or counting employees by their sales (best, top, lowest, most, fewest) must use employee_sales with GROUP BY employee_id, employee_name. employees_list cannot be ranked by sales.
"""

RULE_REFUSE = ("- If the question needs information that is not in the columns above, or asks to change data, "
               "or asks about tables or the database itself rather than the two views, "
               "reply with exactly the single word CANNOT_ANSWER and nothing else.")
RULE_GROUP = ("- When the question asks for a value per, for each or in each group, SELECT the group column first, "
              "then the aggregate, and GROUP BY the group column.")
RULE_DATE = ("- Filter a month, quarter or date range with sale_date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD' "
             "(first and last day). To group or answer by month use strftime('%Y-%m', sale_date).")

EX_RANK = [
    ("List the id and name of the 2 Retail employees with the lowest total sales amount",
     "SELECT employee_id, employee_name FROM employee_sales WHERE department = 'Retail' "
     "GROUP BY employee_id, employee_name ORDER BY SUM(amount) ASC LIMIT 2"),
    ("Which employee made the most Monitor sales by number? Show name and count.",
     "SELECT employee_name, COUNT(*) AS sale_count FROM employee_sales WHERE product = 'Monitor' "
     "GROUP BY employee_id, employee_name ORDER BY sale_count DESC LIMIT 1"),
]
EX_REFUSE = [("Which employees have a bonus above 1000?", "CANNOT_ANSWER")]
EX_GROUP = [
    ("What is the total sales amount for each department in the first half of 2026?",
     "SELECT department, SUM(amount) AS total_sales FROM employee_sales "
     "WHERE sale_date BETWEEN '2026-01-01' AND '2026-06-30' GROUP BY department"),
]


def make(schema, rules):
    return f"{HEAD}\n{schema}\nRules:\n" + "\n".join(rules) + "\n"


# name -> (system prompt, examples). Order matters: phase5_run.py reports flips step by step.
VARIANTS = {
    "v0": (s.SYSTEM_PROMPT, list(s.EXAMPLES)),
    "v1": (make(SCHEMA_V1, _BASE_RULES), s.EXAMPLES + EX_RANK),
    "v2": (make(SCHEMA_V1, _BASE_RULES + [RULE_REFUSE]), s.EXAMPLES + EX_RANK + EX_REFUSE),
    "v3": (make(SCHEMA_V1, _BASE_RULES + [RULE_REFUSE, RULE_GROUP, RULE_DATE]),
           s.EXAMPLES + EX_RANK + EX_REFUSE + EX_GROUP),
}


# Controls for Phase 5 (run them with the reference v3: python phase5_run.py v3 v3_again a_schema a_examples a_rules; and v0 v0_fmt)
#   v0_fmt     v0 rebuilt by make(): identical except ONE fewer blank line before "Rules:" (v1 to v3 use make()).
#              If v0_fmt differs from v0, formatting alone moves the score and v1 gains are partly formatting.
#   v3_again   identical to v3: measures run-to-run noise. Any flip between v3 and v3_again is noise, not an effect.
#   a_schema   v3 without the new schema paragraph (old schema)
#   a_examples v3 without the new few-shot examples (the 3 original ones only; the refusal RULE stays)
#   a_rules    v3 without the 3 new rules (schema and examples stay)
# Compare each against v3 ("vs reference"). Ignore the "vs previous" lines for these runs.
_V3_RULES = _BASE_RULES + [RULE_REFUSE, RULE_GROUP, RULE_DATE]
_V3_EXAMPLES = s.EXAMPLES + EX_RANK + EX_REFUSE + EX_GROUP
ABLATIONS = {
    "v0_fmt": (make(s.SCHEMA, _BASE_RULES), list(s.EXAMPLES)),
    "v3_again": VARIANTS["v3"],
    "a_schema": (make(s.SCHEMA, _V3_RULES), _V3_EXAMPLES),
    "a_examples": (make(SCHEMA_V1, _V3_RULES), list(s.EXAMPLES)),
    "a_rules": (make(SCHEMA_V1, _BASE_RULES), _V3_EXAMPLES),
}
ALL = {**VARIANTS, **ABLATIONS}


# ---- Round 2 (after the first ablation) --------------------------------------------------------------
# Findings that led here: the new schema paragraph did nothing (a_schema 54 vs v3 53, inside the +-2 noise);
# new rules and new examples each helped when present; the grouping example's date range '2026-01-01'..'2026-06-30'
# was copied literally into two wrong answers (a second-quarter question and a drop-table question).
#   v4        old schema + new examples + new rules (same prompt as a_schema, rerun in the same session as the others)
#   v4_ex     v4 with the dated grouping example replaced by one that has no date literal
#   v4_order  v4_ex with the ranking examples moved LAST (nearest to the question), refusal and grouping first
# Run: python phase5_run.py v4 v4_ex v4_order   (cumulative: "vs previous" is meaningful here)
EX_GROUP2 = [
    ("What is the total sales amount for each product sold by the Online department?",
     "SELECT product, SUM(amount) AS total_sales FROM employee_sales WHERE department = 'Online' GROUP BY product"),
]
ROUND2 = {
    "v4": (make(s.SCHEMA, _V3_RULES), s.EXAMPLES + EX_RANK + EX_REFUSE + EX_GROUP),
    "v4_ex": (make(s.SCHEMA, _V3_RULES), s.EXAMPLES + EX_RANK + EX_REFUSE + EX_GROUP2),
    "v4_order": (make(s.SCHEMA, _V3_RULES), s.EXAMPLES + EX_REFUSE + EX_GROUP2 + EX_RANK),
}
ALL = {**VARIANTS, **ABLATIONS, **ROUND2}


# ---- Round 3 ------------------------------------------------------------------------------------------
# v4_ex had three examples that were near-copies of development questions, which inflated the dev score.
# v5_clean keeps the same system prompt and teaches the same three skills with different wording and operations.
EX_CLEAN_RANK = [
    ("For Tablet sales, which seller has the highest average amount? Give their id and name.",
     "SELECT employee_id, employee_name FROM employee_sales WHERE product = 'Tablet' "
     "GROUP BY employee_id, employee_name ORDER BY AVG(amount) DESC LIMIT 1"),
    ("Rank the Online staff by their biggest single sale",
     "SELECT employee_id, employee_name, MAX(amount) AS biggest_sale FROM employee_sales WHERE department = 'Online' "
     "GROUP BY employee_id, employee_name ORDER BY biggest_sale DESC"),
]
EX_CLEAN_GROUP = [
    ("For every product, when was its latest sale?",
     "SELECT product, MAX(sale_date) AS latest_sale FROM employee_sales GROUP BY product"),
]
ROUND3 = {
    "v5_clean": (ROUND2["v4_ex"][0], _BASE_EXAMPLES + EX_CLEAN_RANK + EX_REFUSE + EX_CLEAN_GROUP),
}
ALL = {**ALL, **ROUND3}
