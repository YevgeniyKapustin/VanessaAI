"""What came of what she did by herself, and whether she has felt it yet."""

from __future__ import annotations

import sqlite3

from .sql import add_columns

# Only a thought that pulls her waits to be felt: what was before is over.
_COLUMNS = (
    ("came", "TEXT NOT NULL DEFAULT ''"),
    ("felt", "INTEGER NOT NULL DEFAULT 1"),
)


def upgrade(connection: sqlite3.Connection) -> None:
    add_columns(connection, "thoughts", _COLUMNS)
