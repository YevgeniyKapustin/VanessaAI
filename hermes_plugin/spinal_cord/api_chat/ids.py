"""Numbers for the chats and people an app names by text.

Everything she remembers is kept by number, the way Telegram has it.
"""

from __future__ import annotations

from ...db import Database
from ..reach import FIRST_IN_APP

_SCHEMA = """CREATE TABLE IF NOT EXISTS app_ids (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    UNIQUE (kind, name)
)"""


class Ids:
    def __init__(self, db: Database) -> None:
        self._db = db
        db.write(_SCHEMA)

    def chat(self, session: str) -> int:
        return self._number("chat", session)

    def person(self, name: str) -> int:
        return self._number("person", name)

    def _number(self, kind: str, name: str) -> int:
        self._db.write(
            "INSERT OR IGNORE INTO app_ids (kind, name) VALUES (?, ?)", kind, name
        )
        rows = self._db.rows(
            "SELECT id FROM app_ids WHERE kind = ? AND name = ?", kind, name
        )
        return FIRST_IN_APP + int(rows[0][0])
