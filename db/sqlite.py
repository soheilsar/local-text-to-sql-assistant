import sqlite3
from pathlib import Path

from db.base import VIEWS, Blocked, DatabaseAdapter, Dialect, QueryError
from settings import settings

DB_PATH = Path(__file__).resolve().parent.parent / "company.db"


class SQLiteDialect(Dialect):
    name = "SQLite"

    def month_expr(self, column):
        return f"strftime('%Y-%m', {column})"

    def columns_query(self, view):
        return "SELECT name FROM pragma_table_info(?)", (view,)


class SQLiteAdapter(DatabaseAdapter):
    dialect = SQLiteDialect()

    def __init__(self, path=DB_PATH):
        self.path = Path(path)

    def _open_views_only(self):
        """An in-memory database that holds only a copy of the two views.
        The base tables do not exist here, and the file is detached before the model's SQL runs.
        Copying on every query is fine for this small database, not for a large one."""
        conn = sqlite3.connect(":memory:", uri=True)
        try:
            conn.execute("ATTACH DATABASE ? AS source", (f"{self.path.as_uri()}?mode=ro",))
            for view in VIEWS:
                name = self.dialect.quote(view)
                conn.execute(f"CREATE TABLE {name} AS SELECT * FROM source.{name}")
            conn.commit()
            conn.execute("DETACH DATABASE source")
        except BaseException:
            conn.close()
            raise
        return conn

    def _execute(self, sql, max_rows):
        denied = []

        def authorize(action, table, *_):
            if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and table in VIEWS:
                return sqlite3.SQLITE_OK
            denied.append(table)
            return sqlite3.SQLITE_DENY

        conn = None
        try:
            conn = self._open_views_only()
            conn.set_authorizer(authorize)
            cur = conn.execute(sql)
            return [d[0] for d in cur.description], cur.fetchmany(max_rows)
        except sqlite3.Error as e:
            raise (Blocked if denied else QueryError)(str(e)) from e
        finally:
            if conn is not None:
                conn.close()

    def columns(self, view):
        conn = None
        try:
            conn = self._open_views_only()
            sql, params = self.dialect.columns_query(view)
            return [row[0] for row in conn.execute(sql, params)]
        except sqlite3.Error as e:
            raise QueryError(str(e)) from e
        finally:
            if conn is not None:
                conn.close()


def create_adapter():
    return SQLiteAdapter(settings.sqlite_path)