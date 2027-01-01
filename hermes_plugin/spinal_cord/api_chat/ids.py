"""Numbers for the chats and people an app names by text.

Everything she remembers is kept by number, the way Telegram has it.
"""

from __future__ import annotations

from ...db import Database

# Above every Telegram id, and still a whole number in the browser.
FIRST_IN_APP = 8_000_000_000_000_000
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


def in_app(chat_id: int) -> bool:
    """She only answers there: nothing can be sent to an app that has not asked."""
    return chat_id > FIRST_IN_APP


def recent_app_chats(db: Database, limit: int) -> dict[int, str]:
    """Chat id: who wrote there last. The newest chats first."""
    rows = db.rows(
        # SQLite takes the name from the row with MAX(id).
        "SELECT chat_id, sender_name, MAX(id) AS last FROM messages "
        "WHERE chat_id > ? AND role = 'user' "
        "GROUP BY chat_id ORDER BY last DESC LIMIT ?",
        FIRST_IN_APP,
        limit,
    )
    return {int(chat_id): str(name) for chat_id, name, _ in rows}
