"""What she was at, meant to do and waited for in each chat, for the days between.

The prefrontal cortex holds it only while she thinks (`prefrontal/mind.py`). Here it
lies till a talk, a person or its own moment brings it back, and fades unused.
"""

from __future__ import annotations

from dataclasses import astuple, dataclass
from datetime import timedelta

from ...db import Database

_FADES = timedelta(days=7).total_seconds()
_COLUMNS = "chat_id, doing, ahead, waiting, at, moment, rings"
# Something meant for later lives till its moment and as long after it.
_ALIVE = "MAX(at, moment) > ?"


@dataclass(frozen=True, slots=True)
class Held:
    chat_id: int
    doing: str = ""
    ahead: str = ""
    waiting: str = ""
    # When she wrote it.
    at: float = 0.0
    # When she means to do it; 0: no moment of its own.
    moment: float = 0.0
    # Its moment has not brought it up yet.
    rings: int = 0


@dataclass(frozen=True, slots=True)
class Elsewhere:
    held: Held
    title: str
    person: str


class Intentions:
    def __init__(self, db: Database) -> None:
        self._db = db

    def keep(self, held: Held) -> None:
        self._db.write(
            f"INSERT OR REPLACE INTO mind ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",  # noqa: S608
            *astuple(held),
        )

    def of(self, chat_id: int, now: float) -> Held:
        rows = self._db.rows(
            f"SELECT {_COLUMNS} FROM mind WHERE chat_id = ? AND {_ALIVE}",  # noqa: S608
            chat_id,
            now - _FADES,
        )
        if not rows:
            return Held(chat_id)
        held = Held(*rows[0])
        if held.at > now - _FADES:
            return held
        # Only what has its moment outlives the rest.
        return Held(chat_id, "", held.ahead, "", *rows[0][4:])

    def ripe(self, now: float) -> list[Held]:
        """Their moment has come, and she has not thought of them since."""
        rows = self._db.rows(
            f"SELECT {_COLUMNS} FROM mind WHERE rings AND moment <= ? AND {_ALIVE} "  # noqa: S608
            "ORDER BY moment",
            now,
            now - _FADES,
        )
        return [Held(*row) for row in rows]

    def came_up(self, chat_id: int) -> None:
        self._db.write("UPDATE mind SET rings = 0 WHERE chat_id = ?", chat_id)

    def besides(
        self, chat_id: int, person: int, now: float, limit: int
    ) -> list[Elsewhere]:
        """Of her other chats: about the one who writes first, then the nearest."""
        last = (
            "(SELECT {} FROM messages WHERE chat_id = mind.chat_id AND role = 'user' "
            "ORDER BY id DESC LIMIT 1)"
        )
        rows = self._db.rows(
            f"SELECT {_COLUMNS}, "  # noqa: S608
            "(SELECT title FROM groups WHERE chat_id = mind.chat_id), "
            f"{last.format('sender_name')} FROM mind "
            f"WHERE chat_id != ? AND ahead != '' AND {_ALIVE} "
            f"ORDER BY chat_id > 0 AND {last.format('sender_id')} IS ? DESC, "
            "moment = 0, ABS(moment - ?), at DESC LIMIT ?",
            chat_id,
            now - _FADES,
            person,
            now,
            limit,
        )
        return [
            Elsewhere(Held(*row[:-2]), row[-2] or "", row[-1] or "") for row in rows
        ]
