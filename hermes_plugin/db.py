"""One SQLite file for everything the plugin remembers."""

from __future__ import annotations

import sqlite3
import threading
from typing import Any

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
    portrait TEXT NOT NULL DEFAULT '',
    metrics TEXT NOT NULL DEFAULT '{}'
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
CREATE TABLE IF NOT EXISTS open_threads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    about TEXT NOT NULL,
    due REAL NOT NULL,
    created_at REAL NOT NULL
);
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
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, about TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ignored (
    chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, PRIMARY KEY (chat_id, user_id)
);
"""


_POST_COLUMNS = (
    ("task", "INTEGER NOT NULL DEFAULT 0"),
    ("wish", "TEXT NOT NULL DEFAULT ''"),
    ("done_at", "REAL"),
)


def _upgrade(connection: sqlite3.Connection) -> None:
    """Databases made before notes had a chat: an old note keeps an unknown one."""
    columns = {row[1] for row in connection.execute("PRAGMA table_info(notes)")}
    if "chat_id" not in columns:
        connection.execute("ALTER TABLE notes ADD COLUMN chat_id INTEGER")
    columns = {row[1] for row in connection.execute("PRAGMA table_info(posts)")}
    for name, kind in _POST_COLUMNS:
        if name not in columns:
            connection.execute(f"ALTER TABLE posts ADD COLUMN {name} {kind}")
    # Posts made by a cron line: she reads the line as the wish.
    connection.execute(
        "UPDATE posts SET wish = 'cron line ' || cron WHERE wish = '' AND cron != ''"
    )


class Database:
    """Serialized access: hooks run on the gateway loop and on agent threads."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection
        self._lock = threading.Lock()
        with self._lock:
            connection.executescript(_SCHEMA)
            _upgrade(connection)
            connection.commit()

    def rows(self, sql: str, *params: Any) -> list[tuple]:
        with self._lock:
            return [tuple(row) for row in self._connection.execute(sql, params)]

    def write(self, sql: str, *params: Any) -> int:
        """Run one statement; the number of changed rows."""
        with self._lock:
            cursor = self._connection.execute(sql, params)
            self._connection.commit()
            return cursor.rowcount

    def mark(self, name: str) -> int | None:
        found = self.rows("SELECT value FROM marks WHERE name = ?", name)
        return found[0][0] if found else None

    def set_mark(self, name: str, value: int) -> None:
        self.write("INSERT OR REPLACE INTO marks VALUES (?, ?)", name, value)
