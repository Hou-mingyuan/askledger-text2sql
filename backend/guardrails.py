"""Single entry point for untrusted SQLite queries from either answer provider."""

import sqlite3
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from time import monotonic

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError
from sqlglot.tokens import TokenType

from backend.database import DatabaseUnavailable, read_only
from data import TABLES

MAX_ROWS = 100
MAX_SQL_BYTES = 8192
TIMEOUT_SECONDS = 1.0
FUNCTIONS = frozenset(
    [
        "abs",
        "avg",
        "coalesce",
        "count",
        "date",
        "datetime",
        "dense_rank",
        "group_concat",
        "ifnull",
        "julianday",
        "lag",
        "lead",
        "length",
        "like",
        "lower",
        "max",
        "min",
        "nullif",
        "rank",
        "round",
        "row_number",
        "strftime",
        "substr",
        "substring",
        "sum",
        "time",
        "total",
        "trim",
        "unixepoch",
        "upper",
    ]
)


class QueryRejected(Exception):
    """A read-only rule was violated. Never retry a policy rejection."""


class QueryTimeout(QueryRejected):
    """SQLite was interrupted at the execution deadline."""


class InvalidQuery(Exception):
    """A syntax or column error may be repairable by the SQL generator."""


@dataclass(frozen=True)
class QueryResult:
    sql: str
    columns: list[str]
    rows: list[tuple[str | int | float | None, ...]]


def _allowed_table(database: str | None, name: str | None) -> bool:
    # A COUNT(*) read can preserve the spelling in the query and omit the database.
    return (
        (database or "main").lower() == "main"
        and name is not None
        and name.isascii()
        and name.lower() in TABLES
    )


def _cap_rows(sql: str, query: exp.Select) -> str:
    """Edit only the outer row count so SQLite keeps its original expression semantics."""
    limit = query.args.get("limit")
    if limit is None:
        return f"{sql} LIMIT {MAX_ROWS}"

    value = limit.expression
    if (
        not isinstance(value, exp.Literal)
        or not value.is_int
        or not value.this.isascii()
        or not value.this.isdecimal()
    ):
        raise QueryRejected("LIMIT must be a non-negative integer")

    start, end = value.meta.get("start"), value.meta.get("end")
    if start is None or end is None or sql[start : end + 1] != value.this:
        raise QueryRejected("Could not verify the LIMIT value")
    return f"{sql[:start]}{min(MAX_ROWS, int(value.this))}{sql[end + 1 :]}"


def _validate(sql: str) -> str:
    if not sql.strip():
        raise InvalidQuery("Empty SQL")
    if "\x00" in sql or len(sql) > MAX_SQL_BYTES:
        raise QueryRejected("Invalid SQL length or character")
    try:
        if len(sql.encode("utf-8")) > MAX_SQL_BYTES:
            raise QueryRejected("SQL exceeds the byte limit")
        sql = sql.strip()
        tokens = sqlglot.tokenize(sql, dialect="sqlite")
        if not tokens or tokens[0].token_type != TokenType.SELECT:
            raise QueryRejected("Only a single SELECT is allowed")
        if any(t.comments for t in tokens):
            raise QueryRejected("SQL comments are not allowed")
        if any(t.token_type == TokenType.SEMICOLON for t in tokens[:-1]):
            raise QueryRejected("Only a single SELECT is allowed")
        statements = sqlglot.parse(sql, read="sqlite")
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            raise QueryRejected("Only a single SELECT is allowed")
        query = statements[0]
        if query.find(
            exp.DDL, exp.DML, exp.Command, exp.Into, exp.Lock, exp.With, exp.SetOperation
        ):
            raise QueryRejected("Unsupported statement in SELECT")
        for table in query.find_all(exp.Table):
            if (
                not isinstance(table.this, exp.Identifier)
                or table.catalog
                or not _allowed_table(table.db, table.name)
            ):
                raise QueryRejected("Only the five synthetic tables are available")

        if tokens[-1].token_type == TokenType.SEMICOLON:
            sql = sql[: tokens[-1].start].rstrip()
        return _cap_rows(sql, query)
    except (SqlglotError, RecursionError, ValueError) as exc:
        raise InvalidQuery("Could not parse SQLite SELECT") from exc


class _ReadPolicy:
    denied = False

    def __call__(self, action, first, second, database, source) -> int:
        if source is None:
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and _allowed_table(database, first):
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and second and second.lower() in FUNCTIONS:
                return sqlite3.SQLITE_OK
        self.denied = True
        return sqlite3.SQLITE_DENY


def execute_query(path: Path, sql: str) -> QueryResult:
    """Validate, execute on an isolated connection, and return the exact SQL used."""
    checked = _validate(sql)
    with read_only(path) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 64)
        db.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 64)
        policy = _ReadPolicy()
        db.set_authorizer(policy)
        deadline = monotonic() + TIMEOUT_SECONDS
        db.set_progress_handler(lambda: monotonic() >= deadline, 1000)
        try:
            cursor = db.execute(checked)
            rows = cursor.fetchmany(MAX_ROWS + 1)
        except sqlite3.Error as exc:
            code = getattr(exc, "sqlite_errorcode", None)
            if code == sqlite3.SQLITE_INTERRUPT:
                raise QueryTimeout("Query exceeded the execution deadline") from exc
            if policy.denied or code == sqlite3.SQLITE_AUTH:
                raise QueryRejected("SQLite blocked a restricted operation") from exc
            if code in {
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
                sqlite3.SQLITE_NOTADB,
                sqlite3.SQLITE_CORRUPT,
            }:
                raise DatabaseUnavailable from exc
            raise InvalidQuery("Invalid SQLite query or column") from exc
        if len(rows) > MAX_ROWS:
            raise QueryRejected("Result exceeds the row cap")
        for row in rows:
            for value in row:
                if isinstance(value, bytes) or (isinstance(value, float) and not isfinite(value)):
                    raise QueryRejected("Results must contain JSON-compatible values")
        return QueryResult(checked, [column[0] for column in cursor.description], rows)
