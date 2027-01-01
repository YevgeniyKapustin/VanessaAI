"""A feeling is pleasant or not, and when she spoke last is asked all the time."""

from __future__ import annotations

import sqlite3

from .sql import add_columns


def upgrade(connection: sqlite3.Connection) -> None:
    add_columns(connection, "traces", (("sign", "INTEGER NOT NULL DEFAULT 0"),))
    connection.execute(
        "CREATE INDEX IF NOT EXISTS messages_role ON messages (role, created_at)"
    )
