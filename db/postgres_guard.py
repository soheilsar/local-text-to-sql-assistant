"""Allowlist check on PostgreSQL's own parse tree: one SELECT, the two views, approved functions."""
from pglast import parse_sql
from pglast.parser import ParseError
from pglast.visitors import Visitor

from db.base import VIEWS, Blocked, QueryError

FUNCTIONS = {
    "count", "sum", "avg", "min", "max",
    "round", "abs", "ceil", "ceiling", "floor",
    "lower", "upper", "length", "substr", "substring", "trim", "btrim", "ltrim", "rtrim",
    "replace", "concat", "left", "right", "strpos", "position",
    "to_char", "date_part", "date_trunc", "extract",
    "row_number", "rank", "dense_rank", "string_agg",
}
# casts such as 'x'::regclass would look things up in the catalog, so types are listed too
TYPES = {"int2", "int4", "int8", "numeric", "float4", "float8", "text", "varchar", "bpchar",
         "bool", "date", "timestamp", "interval"}


class _Collector(Visitor):
    def __init__(self):
        self.nodes = []

    def visit(self, ancestors, node):
        self.nodes.append(node)


def check(sql):
    """Raises Blocked for anything outside "read the two views", QueryError for plain mistakes."""
    try:
        statements = parse_sql(sql)
    except ParseError as e:
        raise QueryError(str(e)) from e
    if len(statements) != 1 or type(statements[0].stmt).__name__ != "SelectStmt":
        raise Blocked("only a single SELECT statement is allowed")

    collector = _Collector()
    collector(statements[0].stmt)
    cte_names = {n.ctename for n in collector.nodes if type(n).__name__ == "CommonTableExpr"}
    if any(name.startswith("pg_") for name in cte_names):
        raise Blocked("a WITH name may not start with pg_")

    for node in collector.nodes:
        kind = type(node).__name__
        if kind.endswith("Stmt") and kind != "SelectStmt":
            raise Blocked("only reading is allowed")
        if kind == "SelectStmt" and (node.intoClause or node.lockingClause):
            raise Blocked("SELECT INTO and row locks are not allowed")
        if kind == "WithClause" and node.recursive:
            raise Blocked("recursive queries are not allowed")
        if kind == "RangeVar":
            _check_relation(node, cte_names)
        if kind == "FuncCall":
            *schema, name = [part.sval for part in node.funcname]
            # pg_catalog is how the parser itself writes EXTRACT, SUBSTRING and similar
            if schema not in ([], ["pg_catalog"]) or name not in FUNCTIONS:
                raise QueryError(f"function not allowed: {name}")
        if kind == "TypeName" and node.names[-1].sval not in TYPES:
            raise QueryError(f"type not allowed: {node.names[-1].sval}")
        if kind == "SQLValueFunction" and not node.op.name.startswith(("SVFOP_CURRENT_DATE",
                                                                       "SVFOP_CURRENT_TIME",
                                                                       "SVFOP_LOCALTIME")):
            raise Blocked("session information is not available")


def _check_relation(node, cte_names):
    name, schema = node.relname, node.schemaname
    if schema is None and (name in VIEWS or name in cte_names):
        return
    if schema == "public" and name in VIEWS:
        return
    if schema in ("pg_catalog", "information_schema") or name.startswith("pg_"):
        raise Blocked("the system catalog is not available")
    raise QueryError(f"no such table: {name}")