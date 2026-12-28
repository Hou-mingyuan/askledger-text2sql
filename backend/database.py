"""Trusted schema introspection and read-only connections to the snapshot."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from data import TABLES


class DatabaseUnavailable(Exception):
    """The configured snapshot is missing, busy or incomplete."""


@contextmanager
def read_only(path: Path) -> Iterator[sqlite3.Connection]:
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        db = sqlite3.connect(uri, uri=True, timeout=0)
    except sqlite3.Error as exc:
        raise DatabaseUnavailable from exc
    with closing(db):
        db.execute("PRAGMA query_only = ON")
        db.execute("PRAGMA trusted_schema = OFF")
        yield db


def read_schema(path: Path) -> dict[str, dict[str, str]]:
    try:
        with read_only(path) as db:
            present = {
                row[0] for row in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")
            }
            if not present.issuperset(TABLES):
                raise DatabaseUnavailable
            return {
                table: dict(db.execute("SELECT name, type FROM pragma_table_info(?)", (table,)))
                for table in TABLES
            }
    except sqlite3.Error as exc:
        raise DatabaseUnavailable from exc
