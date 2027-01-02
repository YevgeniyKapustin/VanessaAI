"""The maps of the worlds her body has been in."""

from __future__ import annotations

import sqlite3

from .sql import run

_SCHEMA = """
CREATE TABLE IF NOT EXISTS worlds (
    name TEXT PRIMARY KEY, map TEXT NOT NULL, at REAL NOT NULL
)
"""


def upgrade(connection: sqlite3.Connection) -> None:
    run(connection, _SCHEMA)
