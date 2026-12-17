"""Cards of people plus chat notes: memes, events, recommendations, quotes.

A note belongs to the chat it was made in and is not seen from another one. The
owner's private chat sees them all, also old notes whose chat is unknown.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from ..config.owners import is_owner
from ..core.metrics_schema import PersonMetrics
from ..db import Database
from .relations import owner_floor

KINDS = ("fact", "quote", "glossary", "event", "recommendation")
_MAX_FACTS = 40
_MAX_NOTES = 400
_BODY_LIMIT = 400
_WORD = re.compile(r"\w{3,}")
_NOTE = "id, user_id, kind, title, body"


@dataclass(frozen=True, slots=True)
class Person:
    user_id: int
    name: str
    aliases: tuple[str, ...] = ()
    portrait: str = ""
    metrics: PersonMetrics = field(default_factory=PersonMetrics)


@dataclass(frozen=True, slots=True)
class Note:
    id: int
    user_id: int | None
    kind: str
    title: str
    body: str


def _visible(chat_id: int) -> tuple[str, tuple[int, ...]]:
    """The SQL condition, with its values, for the notes a chat may see."""
    return ("1", ()) if is_owner(chat_id) else ("chat_id = ?", (chat_id,))


def _person(row: tuple) -> Person:
    aliases = tuple(item for item in row[2].split("|") if item)
    metrics = PersonMetrics.from_dict(json.loads(row[4]))
    if is_owner(row[0]):
        metrics = owner_floor(metrics)
    return Person(row[0], row[1], aliases, row[3], metrics)


class Archive:
    def __init__(self, db: Database) -> None:
        self._db = db

    def meet(self, user_id: int, name: str) -> None:
        """Create the card, or remember one more name of a known person."""
        known = self.person(user_id)
        if known is None:
            self._db.write(
                "INSERT INTO people (user_id, name) VALUES (?, ?)", user_id, name
            )
        elif name != known.name and name not in known.aliases:
            self._db.write(
                "UPDATE people SET aliases = ? WHERE user_id = ?",
                "|".join((*known.aliases, name.replace("|", " "))),
                user_id,
            )

    def person(self, user_id: int) -> Person | None:
        rows = self._db.rows("SELECT * FROM people WHERE user_id = ?", user_id)
        return _person(rows[0]) if rows else None

    def people(self) -> list[Person]:
        return [_person(row) for row in self._db.rows("SELECT * FROM people")]

    def update(
        self, user_id: int, *, portrait: str = "", metrics: PersonMetrics | None = None
    ) -> None:
        known = self.person(user_id)
        if known is None:
            return
        merged = known.metrics.merged(metrics) if metrics else known.metrics
        self._db.write(
            "UPDATE people SET portrait = ?, metrics = ? WHERE user_id = ?",
            portrait.strip()[:1000] or known.portrait,
            json.dumps(merged.to_dict(), ensure_ascii=False),
            user_id,
        )

    def add(
        self,
        kind: str,
        body: str,
        *,
        chat_id: int,
        user_id: int | None = None,
        title: str = "",
    ) -> bool:
        """False when the note is empty, of an unknown kind or already known."""
        text = " ".join(body.split())[:_BODY_LIMIT]
        if not text or kind not in KINDS:
            return False
        known = self._db.rows(
            "SELECT 1 FROM notes WHERE body = ? AND user_id IS ? AND chat_id = ?",
            text,
            user_id,
            chat_id,
        )
        if known:
            return False
        self._db.write(
            "INSERT INTO notes (user_id, kind, title, body, created_at, chat_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            user_id,
            kind,
            title.strip()[:120],
            text,
            time.time(),
            chat_id,
        )
        limit = _MAX_FACTS if user_id is not None else _MAX_NOTES
        self._db.write(
            "DELETE FROM notes WHERE user_id IS ?1 AND chat_id = ?2 AND id <= ("
            "SELECT id FROM notes WHERE user_id IS ?1 AND chat_id = ?2 "
            "ORDER BY id DESC LIMIT 1 OFFSET ?3)",
            user_id,
            chat_id,
            limit,
        )
        return True

    def forget(self, note_id: int, chat_id: int) -> bool:
        seen, values = _visible(chat_id)
        sql = f"DELETE FROM notes WHERE id = ? AND {seen}"  # noqa: S608 - constants only
        return self._db.write(sql, note_id, *values) > 0

    def facts(self, user_id: int, chat_id: int, limit: int = 8) -> list[Note]:
        seen, values = _visible(chat_id)
        rows = self._db.rows(
            f"SELECT {_NOTE} FROM notes WHERE user_id = ? AND {seen} "  # noqa: S608 - constants only
            "ORDER BY id DESC LIMIT ?",
            user_id,
            *values,
            limit,
        )
        return [Note(*row) for row in reversed(rows)]

    def search(self, query: str, chat_id: int, limit: int = 6) -> list[Note]:
        """Notes that share the most word stems with the query, best first."""
        stems = {word[:5] for word in _WORD.findall(query.casefold())}
        scored = []
        seen, values = _visible(chat_id)
        sql = f"SELECT {_NOTE} FROM notes WHERE {seen}"  # noqa: S608 - constants only
        for row in self._db.rows(sql, *values):
            words = {
                word[:5] for word in _WORD.findall(f"{row[3]} {row[4]}".casefold())
            }
            if hits := len(stems & words):
                scored.append((hits, row[0], Note(*row)))
        scored.sort(key=lambda item: item[:2], reverse=True)
        return [note for _, _, note in scored[:limit]]
