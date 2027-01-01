"""What came out teaches her: what draws her to a deed and what she feels for a person."""

from __future__ import annotations

import sqlite3

from .sql import add_columns, run

# ``weighed``: a reaction put again teaches nothing new.
_SCHEMA = """
CREATE TABLE IF NOT EXISTS habits (
    act TEXT NOT NULL, chat_id INTEGER NOT NULL, value REAL NOT NULL,
    at REAL NOT NULL, PRIMARY KEY (act, chat_id)
);
CREATE TABLE IF NOT EXISTS weighed (
    chat_id INTEGER NOT NULL, message_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL, sign INTEGER NOT NULL,
    PRIMARY KEY (chat_id, message_id, user_id, sign)
);
CREATE INDEX IF NOT EXISTS messages_sender ON messages (sender_id, created_at)
"""
_PEOPLE = (
    ("warmth", "REAL NOT NULL DEFAULT 0"),
    ("warmed", "REAL NOT NULL DEFAULT 0"),
    ("felt", "INTEGER NOT NULL DEFAULT 0"),
)


def upgrade(connection: sqlite3.Connection) -> None:
    run(connection, _SCHEMA)
    add_columns(connection, "people", _PEOPLE)
    # Whether it called her; unknown for what she heard before.
    add_columns(connection, "messages", (("called", "INTEGER"),))
