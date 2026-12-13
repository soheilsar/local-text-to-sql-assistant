"""Proves the model's SQL can only read the two views. Runs on a temporary COPY of the database."""
import shutil
import sqlite3
import tempfile
from pathlib import Path

import sql_assistant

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
    shutil.copy(sql_assistant.DB_PATH, copy)
    before = copy.read_bytes()
    sql_assistant.DB_PATH = copy          # run_query reads this at call time

    bad = 0
    for sql in MUST_FAIL:
        try:
            sql_assistant.run_query(sql)
            print("PROBLEM, this ran:", sql); bad += 1
        except sqlite3.Error as e:
            print(f"rejected ({e}): {sql}")
    for sql in MUST_WORK:
        try:
            sql_assistant.run_query(sql)
        except sqlite3.Error as e:
            print(f"PROBLEM, this failed ({e}): {sql}"); bad += 1
    if copy.read_bytes() != before:
        print("PROBLEM: the database file changed"); bad += 1

print("OK: only the two views can be read" if not bad else f"{bad} problem(s) found")
