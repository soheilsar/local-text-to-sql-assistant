"""PostgreSQL stability: many good and failing queries, a slow one, then count leftover connections."""
import time

from db.base import QueryError
from db.factory import create_adapter

ROUNDS = 100
QUERIES = [
    "SELECT COUNT(*) FROM employee_sales",              # works
    "SELECT nothing FROM employee_sales",               # fails in the database
    "SELECT 1/0 FROM employees_list",                   # fails while running
    "SELECT * FROM sales",                              # fails in the allowlist
]
SLOW = ("SELECT COUNT(*) FROM employee_sales a, employee_sales b, "
        "employee_sales c, employee_sales d")
OPEN_SESSIONS = ("SELECT COUNT(*) FROM pg_stat_activity "
                 "WHERE usename = current_user AND pid <> pg_backend_pid()")


def main():
    adapter = create_adapter("postgres")
    failed = 0
    for _ in range(ROUNDS):
        for sql in QUERIES:
            try:
                adapter.run_query(sql, 50)
            except QueryError:
                failed += 1
    print(f"{ROUNDS * len(QUERIES)} queries, {failed} failed (expected {ROUNDS * 3})")

    start = time.perf_counter()
    try:
        adapter.run_query(SLOW, 50)
        print("PROBLEM: the slow query finished")
    except QueryError as e:
        print(f"slow query stopped after {time.perf_counter() - start:.1f}s: {str(e).splitlines()[0]}")

    time.sleep(1)
    conn = adapter._connect()
    try:
        left = conn.execute(OPEN_SESSIONS).fetchone()[0]
    finally:
        conn.close()
    print(f"leftover connections: {left}")
    raise SystemExit(0 if left == 0 and failed == ROUNDS * 3 else 1)


if __name__ == "__main__":
    main()