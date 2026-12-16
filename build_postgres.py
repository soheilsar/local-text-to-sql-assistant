"""Builds the sample data in PostgreSQL and creates the read-only role.

  python build_postgres.py        asks for both passwords; REPLACES the two tables and views

Run it as an administrator, against an existing database (default "company").
PGHOST, PGPORT and PGDATABASE override the defaults.
"""
import os
from getpass import getpass

import psycopg
from psycopg import sql

from seed_data import generate

ROLE = "assistant_ro"
HOST = os.environ.get("PGHOST", "localhost")
PORT = os.environ.get("PGPORT", "5432")
DATABASE = os.environ.get("PGDATABASE", "company")

STRUCTURE = """
DROP VIEW IF EXISTS employees_list;
DROP VIEW IF EXISTS employee_sales;
DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS employees;

CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    employee_name TEXT NOT NULL,
    department TEXT NOT NULL
);
CREATE TABLE sales (
    sale_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    product TEXT NOT NULL,
    amount NUMERIC(10,2) NOT NULL,
    sale_date DATE NOT NULL
);
CREATE VIEW employee_sales AS
SELECT e.employee_id, e.employee_name, e.department,
       s.product, s.amount, s.sale_date
FROM employees e JOIN sales s ON e.employee_id = s.employee_id;
CREATE VIEW employees_list AS
SELECT employee_id, employee_name, department FROM employees;
"""


def create_role(cur, password):
    role = sql.Identifier(ROLE)
    exists = cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE,)).fetchone()
    verb = sql.SQL("ALTER" if exists else "CREATE")
    cur.execute(sql.SQL("{} ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}")
                .format(verb, role, sql.Literal(password)))
    database = sql.Identifier(DATABASE)
    for statement in (
        "ALTER ROLE {role} SET default_transaction_read_only = on",
        "ALTER ROLE {role} SET statement_timeout = '5s'",
        "REVOKE ALL ON DATABASE {database} FROM PUBLIC",      # includes temporary tables
        "GRANT CONNECT ON DATABASE {database} TO {role}",
        "REVOKE CREATE ON SCHEMA public FROM PUBLIC",
        "GRANT USAGE ON SCHEMA public TO {role}",
        "GRANT SELECT ON employee_sales, employees_list TO {role}",
    ):
        cur.execute(sql.SQL(statement).format(role=role, database=database))


def main():
    admin_password = getpass("Password of the postgres user: ")
    role_password = getpass(f"New password for {ROLE}: ")
    if not role_password:
        raise SystemExit("The role needs a non-empty password.")
    target = dict(host=HOST, port=PORT, dbname=DATABASE)
    employees, sales = generate()

    # one transaction: everything is created, or nothing is
    with psycopg.connect(**target, user="postgres", password=admin_password) as conn:
        with conn.cursor() as cur:
            cur.execute(STRUCTURE)
            cur.executemany("INSERT INTO employees VALUES (%s,%s,%s)", employees)
            cur.executemany("INSERT INTO sales (employee_id, product, amount, sale_date) "
                            "VALUES (%s,%s,%s,%s)", sales)
            create_role(cur, role_password)
    conn.close()

    # verify as the read-only role, the way the app will connect
    conn = psycopg.connect(**target, user=ROLE, password=role_password, autocommit=True)
    try:
        count, total = conn.execute("SELECT COUNT(*), SUM(amount) FROM employee_sales").fetchone()
        departments = conn.execute("SELECT department, COUNT(*) FROM employees_list "
                                   "GROUP BY department ORDER BY department").fetchall()
        print(f"sales: {count} | total: {total} | departments: {departments}")
        try:
            conn.execute("SELECT * FROM sales")
            print("PROBLEM: the role can read a base table")
        except psycopg.errors.InsufficientPrivilege:
            print("base tables: permission denied (correct)")
    finally:
        conn.close()


if __name__ == "__main__":
    main()