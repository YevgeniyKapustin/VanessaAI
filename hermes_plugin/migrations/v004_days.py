"""What her night leaves of a day."""

from __future__ import annotations

import sqlite3

from .sql import run

_SCHEMA = """
CREATE TABLE IF NOT EXISTS days (
    day TEXT PRIMARY KEY, what TEXT NOT NULL, at REAL NOT NULL
);
"""


def upgrade(connection: sqlite3.Connection) -> None:
    run(connection, _SCHEMA)
