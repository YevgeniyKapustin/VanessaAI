"""What she is at, means to do and waits for in each chat, for the days between.

Each is an item of its own: it stays till it is done or fades unused. The prefrontal
cortex holds them only while she thinks (`prefrontal/mind.py`). Here they lie till a
talk, a person or their own moment brings them back.
"""

from __future__ import annotations

from dataclasses import astuple, dataclass
from datetime import timedelta

from ...db import Database

_FADES = timedelta(days=7).total_seconds()
# A mind holds only a few things of one talk at once.
_AT_ONCE = 7
_KEPT = "chat_id, kind, what, since, at, moment, rings"
_COLUMNS = f"{_KEPT}, id"
# Something meant for later lives till its moment and as long after it.
_ALIVE = "MAX(at, moment) > ?"


@dataclass(frozen=True, slots=True)
class Held:
    chat_id: int
    # 'doing', 'mean' or 'wait'.
    kind: str
    what: str
    # When she first wrote it.
    since: float
    # When she last had it before her eyes.
    at: float
    # When she means to do it; 0: no moment of its own.
    moment: float = 0.0
    # Its moment has not brought it up yet.
    rings: int = 0
    number: int = 0


@dataclass(frozen=True, slots=True)
class Elsewhere:
    held: Held
    title: str
    person: str


class Intentions:
    def __init__(self, db: Database) -> None:
        self._db = db

    def add(self, held: Held) -> None:
        self._db.write(
            f"INSERT INTO intentions ({_KEPT}) VALUES (?, ?, ?, ?, ?, ?, ?)",  # noqa: S608
            *astuple(held)[:-1],
        )

    def change(self, held: Held) -> None:
        self._db.write(
            f"UPDATE intentions SET ({_KEPT}) = (?, ?, ?, ?, ?, ?, ?) WHERE id = ?",  # noqa: S608
            *astuple(held),
        )

    def drop(self, number: int) -> None:
        self._db.write("DELETE FROM intentions WHERE id = ?", number)

    def seen(self, number: int, now: float) -> None:
        self._db.write("UPDATE intentions SET at = ? WHERE id = ?", now, number)

    def came_up(self, number: int) -> None:
        self._db.write("UPDATE intentions SET rings = 0 WHERE id = ?", number)

    def of(self, chat_id: int, now: float) -> list[Held]:
        """All that lives of this chat."""
        return self._alive(f"chat_id = ? AND {_ALIVE} ORDER BY id", chat_id, now)

    def find(self, number: int, now: float) -> Held | None:
        """An item with a number she is shown, of any chat."""
        where = f"id = ? AND kind != 'doing' AND {_ALIVE}"
        found = self._alive(where, number, now)
        return found[0] if found else None

    def everything(self, now: float) -> list[Held]:
        """All that lives, of every chat."""
        return self._alive(f"? AND {_ALIVE} ORDER BY id", 1, now)

    def before_eyes(self, chat_id: int, now: float) -> list[Held]:
        """What she is at, and of the rest only as much as a mind holds."""
        doing = [held for held in self.of(chat_id, now) if held.kind == "doing"]
        where = (
            f"chat_id = ? AND kind != 'doing' AND {_ALIVE} "
            "ORDER BY moment = 0, ABS(moment - ?), id DESC LIMIT ?"
        )
        rest = self._alive(where, chat_id, now, now, _AT_ONCE)
        return doing + sorted(rest, key=lambda held: held.number)

    def ripe(self, now: float) -> list[Held]:
        """Their moment has come, and she has not thought of them since."""
        where = f"rings AND moment <= ? AND {_ALIVE} ORDER BY moment"
        return self._alive(where, now, now)

    def besides(
        self, chat_id: int, person: int, now: float, limit: int
    ) -> list[Elsewhere]:
        """Of her other chats: about the one who writes first, then the nearest."""
        last = (
            "(SELECT {} FROM messages WHERE chat_id = intentions.chat_id "
            "AND role = 'user' ORDER BY id DESC LIMIT 1)"
        )
        rows = self._db.rows(
            f"SELECT {_COLUMNS}, "  # noqa: S608
            "(SELECT title FROM groups WHERE chat_id = intentions.chat_id), "
            f"{last.format('sender_name')} FROM intentions "
            f"WHERE chat_id != ? AND kind = 'mean' AND {_ALIVE} "
            f"ORDER BY chat_id > 0 AND {last.format('sender_id')} IS ? DESC, "
            "moment = 0, ABS(moment - ?), at DESC, id DESC LIMIT ?",
            chat_id,
            now - _FADES,
            person,
            now,
            limit,
        )
        return [
            Elsewhere(Held(*row[:-2]), row[-2] or "", row[-1] or "") for row in rows
        ]

    def _alive(self, where: str, first: float, now: float, *rest: float) -> list[Held]:
        """``where`` takes ``first``, then what still lives, then ``rest``."""
        sql = f"SELECT {_COLUMNS} FROM intentions WHERE {where}"  # noqa: S608
        return [Held(*row) for row in self._db.rows(sql, first, now - _FADES, *rest)]
