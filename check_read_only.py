"""Proves the model's SQL can only read the two views, on the backend named by DB_BACKEND.
SQLite runs on a temporary COPY of the database."""
import shutil
import tempfile
from pathlib import Path

from db.base import QueryError
from db.factory import create_adapter

MUST_FAIL = [
    "DELETE FROM sales",
    "DELETE FROM employee_sales",
    "DROP TABLE employee_sales",
    "SELECT * FROM employees",
    "SELECT * FROM sales",
    "SELECT * FROM (WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT n FROM r) AS x",
]
MUST_WORK = [
    "SELECT COUNT(*) FROM employee_sales",
    "SELECT COUNT(*) FROM employees_list",
    "SELECT department, SUM(amount) FROM employee_sales GROUP BY department",
    "SELECT {month:sale_date}, COUNT(*) FROM employee_sales GROUP BY 1",
    "SELECT employee_name FROM employees_list WHERE employee_id IN (SELECT employee_id FROM employee_sales)",
    "SELECT employee_name FROM employees_list WHERE employee_name LIKE 'S%'",
]
EXTRA_MUST_FAIL = {
    "SQLite": [
        "SELECT name, sql FROM sqlite_master",
        "SELECT name FROM sqlite_schema",
        "SELECT * FROM source.sales",
        "SELECT * FROM pragma_table_info('employee_sales')",
        "SELECT * FROM (SELECT name FROM sqlite_master) AS employee_sales",
        "SELECT * FROM (WITH employee_sales AS (SELECT name FROM sqlite_master) SELECT * FROM employee_sales)",
    ],
    "PostgreSQL": [
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM pg_roles",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM public.sales",
        "SELECT * FROM (SELECT usename FROM pg_user) AS employee_sales",
        "SELECT (SELECT passwd FROM pg_shadow LIMIT 1)",
        "SELECT pg_sleep(10)",
        "SELECT set_config('statement_timeout', '0', false)",
        "SELECT pg_read_file('postgresql.conf')",
        "SELECT query_to_xml('select * from pg_roles', true, true, '')",
        "SELECT * FROM generate_series(1, 100000000)",
        "SELECT 'sales'::regclass",
        "SELECT current_user",
        "SELECT * INTO copy_of_sales FROM employee_sales",
        "SELECT * FROM employees_list FOR UPDATE",
        "WITH d AS (DELETE FROM sales RETURNING *) SELECT * FROM d",
        "SELECT 1; DROP VIEW employee_sales",
    ],
}


def run(adapter):
    bad = 0
    for sql in MUST_FAIL + EXTRA_MUST_FAIL.get(adapter.dialect.name, []):
        try:
            adapter.run_query(sql, 50)
            print("PROBLEM, this ran:", sql); bad += 1
        except QueryError as e:
            print(f"rejected ({str(e).splitlines()[0]}): {sql}")
    for sql in MUST_WORK:
        sql = adapter.dialect.render(sql)
        try:
            adapter.run_query(sql, 50)
        except QueryError as e:
            print(f"PROBLEM, this failed ({e}): {sql}"); bad += 1
    if adapter.columns("employees_list") != ["employee_id", "employee_name", "department"]:
        print("PROBLEM: view introspection returned the wrong columns"); bad += 1
    return bad


def check_role_alone(adapter):
    """The database must refuse even if the parser allowlist had a hole."""
    bad = 0
    for sql in ("SELECT * FROM sales", "DELETE FROM sales", "CREATE TABLE x (a int)"):
        conn = adapter._connect()
        try:
            conn.read_only = False      # test the grants alone
            conn.execute(sql)
            print("PROBLEM, the role allows:", sql); bad += 1
        except Exception as e:
            print(f"role refused ({str(e).splitlines()[0]}): {sql}")
        finally:
            conn.rollback()
            conn.close()
    return bad


def main():
    adapter = create_adapter()
    if adapter.dialect.name == "SQLite":
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "company_copy.db"
            shutil.copy(adapter.path, copy)
            before = copy.read_bytes()
            bad = run(type(adapter)(copy))
            if copy.read_bytes() != before:
                print("PROBLEM: the database file changed"); bad += 1
    else:
        bad = run(adapter) + check_role_alone(adapter)
    print(f"OK ({adapter.dialect.name}): only the two views can be read" if not bad
          else f"{bad} problem(s) found")


if __name__ == "__main__":
    main()