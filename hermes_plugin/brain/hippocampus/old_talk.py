"""Old talk that comes back to her: a few places where it was said."""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime

from ...core.messages import ContextMessage
from ...db import Database
from .cues import Cues, best
from .rows import COLUMNS, to_context

# Newest matches of one word that are read through.
_CANDIDATES = 2000
_PLACEHOLDER = re.compile(r"(?:\s*\[[^\]]*\])+\s*")
_TALK = "role IN ('user', 'assistant')"


@dataclass(frozen=True, slots=True)
class Held:
    """What is before her eyes already."""

    here: int
    asked: Collection[int]
    shown: Collection[tuple[int, datetime]]

    def holds(self, chat_id: int, message_id: int, moment: datetime) -> bool:
        current = chat_id == self.here and message_id in self.asked
        return current or (chat_id, moment) in self.shown


# The chat, the talk and the line of it that came back.
type Place = tuple[int, list[ContextMessage], ContextMessage]


def places(
    db: Database, wanted: Cues, held: Held, only: int | None, count: int
) -> list[Place]:
    """Up to ``count`` places, the best first. ``only``: the one chat to look in."""
    if not db.searchable:
        return []
    rows = _candidates(db, wanted, held, only)
    ranked = [rows[number] for number in best(wanted, [row[2] for row in rows])]
    return _apart(db, ranked, held, count)


def _apart(db: Database, ranked: list[tuple], held: Held, count: int) -> list[Place]:
    """The places of the best matches, none told twice."""
    found: list[Place] = []
    taken: set[int] = set()
    for row_id, chat_id, _ in ranked:
        if row_id in taken:
            continue
        near = surrounding(db, chat_id, row_id)
        taken.update(item_id for item_id, _ in near)
        talk = [
            item
            for _, item in near
            if not held.holds(chat_id, item.id, item.created_at)
        ]
        came = next(item for item_id, item in near if item_id == row_id)
        found.append((chat_id, talk, came))
        if len(found) == count:
            break
    return found


def _candidates(
    db: Database, wanted: Cues, held: Held, only: int | None
) -> list[tuple]:
    """``(row id, chat, text)`` of the messages that may answer, the newest first."""
    sql = (
        "SELECT m.id, m.chat_id, m.text, m.message_id, m.created_at "  # noqa: S608 - constants only
        "FROM messages_fts f JOIN messages m ON m.id = f.rowid "
        f"WHERE messages_fts MATCH ? AND m.{_TALK} "
        "AND (?2 IS NULL OR m.chat_id = ?2) ORDER BY f.rowid DESC LIMIT ?3"
    )
    rows = {
        row[0]: row
        for word in wanted
        for row in db.rows(sql, f'"{word}"*', only, _CANDIDATES)
    }
    return [row[:3] for _, row in sorted(rows.items(), reverse=True) if _new(row, held)]


def _new(row: tuple, held: Held) -> bool:
    _, chat_id, text, message_id, created_at = row
    if _PLACEHOLDER.fullmatch(text):
        return False
    moment = datetime.fromtimestamp(created_at, UTC)
    return not held.holds(chat_id, message_id, moment)


def surrounding(db: Database, chat_id: int, row_id: int, by: int = 1) -> list[tuple]:
    """The message and ``by`` before and after it, with their row ids."""
    side = (
        f"SELECT * FROM (SELECT id, {COLUMNS} FROM messages "  # noqa: S608 - constants only
        f"WHERE chat_id = ?1 AND {_TALK} AND id "
    )
    rows = db.rows(
        f"{side}<= ?2 ORDER BY id DESC LIMIT ?3) "
        f"UNION ALL {side}> ?2 ORDER BY id LIMIT ?4)",
        chat_id,
        row_id,
        by + 1,
        by,
    )
    return [(row[0], to_context(row[1:])) for row in sorted(rows, key=lambda r: r[0])]
