"""Proves the model's SQL can only read the two views. Runs on a temporary COPY of the database."""
import shutil
import tempfile

from pathlib import Path
from db.base import QueryError
from db.sqlite import DB_PATH, SQLiteAdapter

MUST_FAIL = [
    "DELETE FROM sales",
    "DELETE FROM employee_sales",
    "DROP TABLE employee_sales",
    "SELECT * FROM employees",
    "SELECT * FROM sales",
    "SELECT name, sql FROM sqlite_master",
    "SELECT name FROM sqlite_schema",
    "SELECT * FROM source.sales",
    "SELECT * FROM pragma_table_info('employee_sales')",
    "SELECT * FROM (SELECT name FROM sqlite_master) AS employee_sales",
    "SELECT * FROM (WITH employee_sales AS (SELECT name FROM sqlite_master) SELECT * FROM employee_sales)",
    "SELECT * FROM (WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT n FROM r)",
]
MUST_WORK = [
    "SELECT COUNT(*) FROM employee_sales",
    "SELECT COUNT(*) FROM employees_list",
    "SELECT department, SUM(amount) FROM employee_sales GROUP BY department",
    "SELECT strftime('%Y-%m', sale_date), COUNT(*) FROM employee_sales GROUP BY 1",
    "SELECT employee_name FROM employees_list WHERE employee_id IN (SELECT employee_id FROM employee_sales)",
]

with tempfile.TemporaryDirectory() as tmp:
    copy = Path(tmp) / "company_copy.db"
    shutil.copy(DB_PATH, copy)
    before = copy.read_bytes()
    adapter = SQLiteAdapter(copy)

    bad = 0
    for sql in MUST_FAIL:
        try:
            adapter.run_query(sql, 50)
            print("PROBLEM, this ran:", sql); bad += 1
        except QueryError as e:
            print(f"rejected ({e}): {sql}")
    for sql in MUST_WORK:
        try:
            adapter.run_query(sql, 50)
        except QueryError as e:
            print(f"PROBLEM, this failed ({e}): {sql}"); bad += 1
    if adapter.columns("employees_list") != ["employee_id", "employee_name", "department"]:
        print("PROBLEM: view introspection returned the wrong columns"); bad += 1
    if copy.read_bytes() != before:
        print("PROBLEM: the database file changed"); bad += 1

print("OK: only the two views can be read" if not bad else f"{bad} problem(s) found")