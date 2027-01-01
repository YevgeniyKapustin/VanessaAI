"""Every intention is an item of its own."""

from __future__ import annotations

import sqlite3

from .sql import run

_SCHEMA = """
CREATE TABLE IF NOT EXISTS intentions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    what TEXT NOT NULL,
    since REAL NOT NULL,
    at REAL NOT NULL,
    moment REAL NOT NULL,
    rings INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS intentions_chat ON intentions (chat_id);
"""


def upgrade(connection: sqlite3.Connection) -> None:
    run(connection, _SCHEMA)
