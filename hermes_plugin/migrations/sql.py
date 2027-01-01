"""What the steps share. Released steps use it, so it only grows."""

from __future__ import annotations

import sqlite3


def run(connection: sqlite3.Connection, script: str) -> None:
    """Statements one by one: ``executescript`` commits, and a step must not.

    So no ``;`` inside a statement.
    """
    for statement in script.split(";"):
        if statement.strip():
            connection.execute(statement)


def add_columns(
    connection: sqlite3.Connection, table: str, wanted: tuple[tuple[str, str], ...]
) -> None:
    """Those of the columns that the table does not have yet."""
    columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    for name, kind in wanted:
        if name not in columns:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
