"""One SQLite file for everything the plugin remembers."""

from __future__ import annotations

import sqlite3
import threading
from typing import Any

from .db_index import index_talk
from .migrations.runner import migrate


class Database:
    """Serialized access: hooks run on the gateway loop and on agent threads."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection
        self._lock = threading.Lock()
        with self._lock:
            migrate(connection)
            self.searchable = index_talk(connection)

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
