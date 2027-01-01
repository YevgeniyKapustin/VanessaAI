"""Feelings and notes get a strength, and an answer is no verdict after two hours."""

from __future__ import annotations

import sqlite3
import time

from .sql import add_columns

_TRACES = (
    ("strength", "INTEGER NOT NULL DEFAULT 2"),
    ("said", "TEXT NOT NULL DEFAULT ''"),
)
_NOTES = (
    ("strength", "REAL NOT NULL DEFAULT 2"),
    ("recalled", "REAL NOT NULL DEFAULT 0"),
)


def upgrade(connection: sqlite3.Connection) -> None:
    add_columns(connection, "traces", _TRACES)
    add_columns(connection, "notes", _NOTES)
    # Nothing is to be lost on this day: every note counts as just come to mind.
    connection.execute(
        "UPDATE notes SET recalled = ? WHERE recalled = 0", (time.time(),)
    )
    add_columns(connection, "initiatives", (("took", "REAL"),))
    columns = {row[1] for row in connection.execute("PRAGMA table_info(initiatives)")}
    if "landed" in columns:
        connection.execute("ALTER TABLE initiatives DROP COLUMN landed")
