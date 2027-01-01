"""One SQLite file for everything the plugin remembers."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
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


class ReadOnly(Database):
    """For somebody who only looks at it: nothing is migrated and nothing written.

    A database that is not there yet is not made: it reads as one with no tables.
    """

    def __init__(self, path: Path) -> None:
        place = f"{path.as_uri()}?mode=ro" if path.exists() else ":memory:"
        self._connection = sqlite3.connect(
            place, uri=True, timeout=5, check_same_thread=False
        )
        self._lock = threading.Lock()
        self.searchable = False

    def close(self) -> None:
        self._connection.close()
