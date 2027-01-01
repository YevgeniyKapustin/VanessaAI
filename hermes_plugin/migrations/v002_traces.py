"""Traces that fade, and what she expected of her own messages."""

from __future__ import annotations

import sqlite3

from .sql import add_columns, run

_SCHEMA = """
CREATE TABLE IF NOT EXISTS traces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    what TEXT NOT NULL,
    at REAL NOT NULL
);
"""
# What she expected of her own message, and the first answer to it.
_EXPECTED = ("expected", "TEXT NOT NULL DEFAULT ''")
_CAME = ("came", "TEXT NOT NULL DEFAULT ''")


def upgrade(connection: sqlite3.Connection) -> None:
    run(connection, _SCHEMA)
    add_columns(connection, "unsaid", (_EXPECTED,))
    add_columns(connection, "initiatives", (_EXPECTED, _CAME))
