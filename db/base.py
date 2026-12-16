"""Backend-neutral interfaces. Nothing here knows about a particular database."""
import re
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal

VIEWS = ("employee_sales", "employees_list")


class QueryError(Exception):
    """The database could not run the query."""


class Blocked(QueryError):
    """The query tried to do something other than read the two views."""


class Dialect(ABC):
    name: str
    limit_word = "LIMIT"

    def quote(self, identifier):
        return '"' + identifier.replace('"', '""') + '"'

    def limit(self, select_sql, n):
        """Takes the whole query, so a TOP-style dialect can override this."""
        return f"{select_sql} {self.limit_word} {n}"

    def render(self, sql):
        """Fills dialect placeholders in gold SQL, e.g. {month:sale_date}."""
        return re.sub(r"\{month:(\w+)\}", lambda m: self.month_expr(m.group(1)), sql)

    @abstractmethod
    def month_expr(self, column):
        """SQL expression that turns a date column into 'YYYY-MM'."""

    @abstractmethod
    def columns_query(self, view):
        """(sql, params) returning one column name per row, in view order."""


def _plain(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


class DatabaseAdapter(ABC):
    dialect: Dialect

    def run_query(self, sql, max_rows):
        """Read-only execution. Returns (columns, rows) with plain Python values."""
        columns, rows = self._execute(sql, max_rows)
        return columns, [tuple(_plain(v) for v in row) for row in rows]

    @abstractmethod
    def _execute(self, sql, max_rows):
        """Raise Blocked or QueryError, never a driver exception."""

    @abstractmethod
    def columns(self, view):
        """Column names of one view."""

    def close(self):
        """Nothing to do for adapters that open one connection per query."""