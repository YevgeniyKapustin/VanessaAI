"""Cards of people plus chat notes: memes, events, recommendations, quotes.

She remembers every note wherever she is, the way a person does. A note keeps
the chat it came from, so she knows what she was told in private.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass

from ....db import Database
from ...amygdala import attitude
from ...hippocampus import forgetting
from ...hippocampus.cues import Cues, cues, scores

KINDS = ("moment", "fact", "quote", "glossary", "event", "recommendation")
# Kinds that are about one person, not about the chat.
PERSONAL = frozenset({"moment", "fact", "quote"})
_MAX_FACTS = 40
_MAX_NOTES = 400
_BODY_LIMIT = 400
# By name: an old database has columns of its own between these.
_PERSON = "user_id, name, aliases, portrait, warmth, warmed"
_NOTE = "id, user_id, kind, title, body, chat_id, strength, recalled"


@dataclass(frozen=True, slots=True)
class Person:
    user_id: int
    name: str
    aliases: tuple[str, ...] = ()
    portrait: str = ""
    # What she feels for them now, -1 to 1.
    warmth: float = 0


@dataclass(frozen=True, slots=True)
class Note:
    id: int
    user_id: int | None
    kind: str
    title: str
    body: str
    chat_id: int | None = None
    strength: float = 2
    # When it last came to her mind.
    recalled: float = 0

    @property
    def held(self) -> float:
        return forgetting.now_held(self.recalled, self.strength)


def _person(row: tuple) -> Person:
    aliases = tuple(item for item in row[2].split("|") if item)
    return Person(row[0], row[1], aliases, row[3], attitude.held(row[4], row[5]))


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
        rows = self._db.rows(
            f"SELECT {_PERSON} FROM people WHERE user_id = ?",  # noqa: S608 - constants only
            user_id,
        )
        return _person(rows[0]) if rows else None

    def people(self) -> list[Person]:
        rows = self._db.rows(f"SELECT {_PERSON} FROM people")  # noqa: S608 - constants only
        return [_person(row) for row in rows]

    def update(self, user_id: int, *, portrait: str = "") -> None:
        if portrait.strip():
            self._db.write(
                "UPDATE people SET portrait = ? WHERE user_id = ?",
                portrait.strip()[:1000],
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
        now = time.time()
        self._db.write(
            "INSERT INTO notes (user_id, kind, title, body, created_at, chat_id, "
            "strength, recalled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            user_id,
            kind,
            title.strip()[:120],
            text,
            now,
            chat_id,
            forgetting.new_strength(self._db, chat_id),
            now,
        )
        limit = _MAX_FACTS if user_id is not None else _MAX_NOTES
        forgetting.trim(self._db, user_id, chat_id, limit)
        return True

    def forget(self, note_id: int) -> bool:
        return self._db.write("DELETE FROM notes WHERE id = ?", note_id) > 0

    def recalled(self, numbers: Iterable[int]) -> None:
        """These came to her mind in a turn of hers."""
        forgetting.grow(self._db, numbers)

    def facts(self, user_id: int, limit: int = -1) -> list[Note]:
        """What she keeps about a person, the best held first; -1: all of it."""
        rows = self._db.rows(
            f"SELECT {_NOTE} FROM notes WHERE user_id = ? "  # noqa: S608 - constants only
            "ORDER BY id DESC",
            user_id,
        )
        notes = sorted((Note(*row) for row in rows), key=lambda note: -note.held)
        return notes if limit < 0 else notes[:limit]

    def search(self, query: str, limit: int = 6) -> list[Note]:
        """What she looks up on purpose: forgotten ones too."""
        found = self._scored(cues("", query))
        found.sort(key=lambda one: (-one[0], -one[1].held))
        return [note for _, note in found[:limit]]

    def ranked(self, wanted: Cues) -> list[Note]:
        """Those that come by themselves: the touched and still held, best first."""
        found = [
            (score * note.held, note)
            for score, note in self._scored(wanted)
            if forgetting.comes(note.held)
        ]
        return [note for _, note in sorted(found, key=lambda one: -one[0])]

    def _scored(self, wanted: Cues) -> list[tuple[float, Note]]:
        """Notes that answer to the cues with how well, the newer first."""
        rows = self._db.rows(f"SELECT {_NOTE} FROM notes ORDER BY id DESC")  # noqa: S608 - constants only
        found = scores(wanted, [f"{row[3]} {row[4]}" for row in rows])
        return [
            (score, Note(*row))
            for score, row in zip(found, rows, strict=True)
            if score > 0
        ]
