"""One moment of one bot: where the regions read from, and how they tell it."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import tzinfo
from pathlib import Path
from typing import Any

from ...brain.hypothalamus.tiredness import Tiredness
from ...brain.hypothalamus.zone import chat_zone
from ...db import Database, ReadOnly
from ...spinal_cord.signal import is_group
from ..bots import settings_of

DAY = 86400
# A long text is for reading whole only where it was written.
_LONG = 1500

type Row = dict[str, Any]
type Block = dict[str, Any]
type Region = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Scan:
    db: Database
    # The turns as Hermes keeps them: reasoning and tools.
    turns: Database
    home: Path
    zone: tzinfo
    now: float
    chats: dict[int, str] = field(default_factory=dict)

    @property
    def tiredness(self) -> Tiredness:
        return Tiredness(self.db, self.zone)

    def place(self, chat_id: int) -> Row:
        """Where it was: a group, somebody's private chat or nowhere."""
        if not chat_id:
            return {}
        key = "group" if is_group(chat_id) else "private"
        return {key: self.chats.get(chat_id, "")}


@contextmanager
def scanned(home: Path) -> Iterator[Scan]:
    from plugins.plugin_storage import plugin_data_dir

    db = ReadOnly(Path(plugin_data_dir("vanessa")) / "data.db")
    turns = ReadOnly(home / "state.db")
    zone = chat_zone(str(settings_of(home).get("timezone") or ""))
    try:
        yield Scan(db, turns, home, zone, time.time(), _chats(db))
    finally:
        db.close()
        turns.close()


def _chats(db: Database) -> dict[int, str]:
    """The title of a group or the name of who writes in private."""
    try:
        people = db.rows(
            # SQLite takes the name from the row with MAX(id).
            "SELECT chat_id, sender_name, MAX(id) FROM messages "
            "WHERE role = 'user' AND chat_id > 0 GROUP BY chat_id"
        )
        titles = db.rows("SELECT chat_id, title FROM groups")
    except sqlite3.Error:  # nobody has written to this bot yet
        return {}
    return {chat: name or "" for chat, name, _ in people} | dict(titles)


def region(*blocks: Block | None, at: float = 0.0) -> Region:
    """``at``: when it last worked; by default its newest line says so."""
    found = [block for block in blocks if block]
    lines = [row.get("at") or 0.0 for block in found for row in block.get("rows", ())]
    return {"at": at or max(lines, default=0.0), "blocks": found}


def lines(key: str, found: Iterable[Row]) -> Block | None:
    rows = list(found)
    return {"key": key, "rows": rows} if rows else None


def bars(key: str, found: Iterable[tuple[str, float]]) -> Block | None:
    """Each from -1 to 1: what it is of and how much."""
    shown = [{"text": text, "value": round(value, 3)} for text, value in found]
    return {"key": key, "bars": shown} if shown else None


def gauge(
    key: str, value: float, *, least: float = 0.0, mark: float | None = None
) -> Block:
    """One value up to 1; ``mark``: where something changes."""
    block = {"key": key, "value": round(value, 3), "least": least}
    return block if mark is None else block | {"mark": round(mark, 3)}


def counts(key: str, found: dict[str, int]) -> Block | None:
    known = {name: int(count or 0) for name, count in found.items()}
    return {"key": key, "counts": known} if any(known.values()) else None


def clip(text: str | None, most: int = _LONG) -> str:
    text = (text or "").strip()
    return text if len(text) <= most else text[:most] + " …"
