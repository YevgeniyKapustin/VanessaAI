"""The database as ``main`` had it, whatever an older host still lacks of it."""

from __future__ import annotations

import sqlite3

from .sql import add_columns, run

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    message_id INTEGER,
    role TEXT NOT NULL,
    sender_id INTEGER,
    sender_name TEXT,
    text TEXT NOT NULL,
    reply_to_message_id INTEGER,
    reply_to_sender_id INTEGER,
    reply_to_sender_name TEXT,
    reply_to_text TEXT,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS messages_chat ON messages (chat_id, id);
CREATE TABLE IF NOT EXISTS groups (
    chat_id INTEGER PRIMARY KEY, title TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS marks (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS people (
    user_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    aliases TEXT NOT NULL DEFAULT '',
    portrait TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    kind TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL,
    created_at REAL NOT NULL,
    chat_id INTEGER
);
CREATE INDEX IF NOT EXISTS notes_user ON notes (user_id, kind);
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    cron TEXT NOT NULL DEFAULT '',
    next_run REAL NOT NULL,
    created_by INTEGER,
    task INTEGER NOT NULL DEFAULT 0,
    wish TEXT NOT NULL DEFAULT '',
    done_at REAL
);
DROP TABLE IF EXISTS open_threads;
CREATE TABLE IF NOT EXISTS initiatives (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    message_id INTEGER NOT NULL,
    user_id INTEGER,
    sent_at REAL NOT NULL,
    landed INTEGER
);
CREATE TABLE IF NOT EXISTS unsaid (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    kept TEXT NOT NULL,
    whole TEXT NOT NULL,
    sent_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS answers_session ON answers (session_id, sent_at);
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, about TEXT NOT NULL
);
"""


_POST_COLUMNS = (
    ("task", "INTEGER NOT NULL DEFAULT 0"),
    ("wish", "TEXT NOT NULL DEFAULT ''"),
    ("done_at", "REAL"),
)
# Why she answered a heard message or kept quiet: the gate verdict.
_MESSAGE_COLUMNS = (("replied", "INTEGER"), ("reason", "TEXT"))


def upgrade(connection: sqlite3.Connection) -> None:
    """The tables, then the columns that older ones were made without."""
    run(connection, _SCHEMA)
    # An old note keeps an unknown chat.
    add_columns(connection, "notes", (("chat_id", "INTEGER"),))
    add_columns(connection, "messages", _MESSAGE_COLUMNS)
    add_columns(connection, "posts", _POST_COLUMNS)
    # Posts made by a cron line: she reads the line as the wish.
    connection.execute(
        "UPDATE posts SET wish = 'cron line ' || cron WHERE wish = '' AND cron != ''"
    )
