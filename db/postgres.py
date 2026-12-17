"""PostgreSQL backend. Safety layers: parser allowlist, then a role that can only SELECT the views.
The password is read by libpq from pgpass.conf (or PGPASSWORD), never from this repo."""
import os

import psycopg

from db import postgres_guard
from db.base import Blocked, DatabaseAdapter, Dialect, QueryError

TIMEOUT_MS = 5000


class PostgresDialect(Dialect):
    name = "PostgreSQL"

    def month_expr(self, column):
        return f"to_char({column}, 'YYYY-MM')"

    def columns_query(self, view):
        return ("SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position"), (view,)


class PostgresAdapter(DatabaseAdapter):
    dialect = PostgresDialect()

    def __init__(self):
        self.settings = {
            "host": os.environ.get("PGHOST", "localhost"),
            "port": os.environ.get("PGPORT", "5432"),
            "dbname": os.environ.get("PGDATABASE", "company"),
            "user": "assistant_ro",
            "connect_timeout": 5,
            "options": f"-c search_path=public -c statement_timeout={TIMEOUT_MS}",
        }

    def _connect(self):
        conn = psycopg.connect(**self.settings)
        conn.read_only = True
        return conn

    def _execute(self, sql, max_rows):
        postgres_guard.check(sql)
        try:
            # "with" rolls back or commits and always closes the connection.
            # The named (server-side) cursor sends only the rows we fetch.
            with self._connect() as conn, conn.cursor(name="assistant") as cur:
                cur.execute(sql)
                rows = cur.fetchmany(max_rows)
                return [d.name for d in cur.description], rows
        except (psycopg.errors.InsufficientPrivilege, psycopg.errors.ReadOnlySqlTransaction) as e:
            raise Blocked(str(e)) from e
        except psycopg.Error as e:
            raise QueryError(str(e)) from e

    def columns(self, view):
        try:
            with self._connect() as conn:
                return [row[0] for row in conn.execute(*self.dialect.columns_query(view))]
        except psycopg.Error as e:
            raise QueryError(str(e)) from e


def create_adapter():
    return PostgresAdapter()