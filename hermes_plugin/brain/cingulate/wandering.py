"""Where her thoughts wander when nobody asks anything of her: the default mode.

A few pieces of her own life come to mind at random, what weighs more to her more
often. No model is asked for it.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from html import escape

from ...config.settings import settings
from ...db import Database
from ..hippocampus.intentions import Held
from ..hippocampus.journal import Journal
from ..hippocampus.old_talk import surrounding
from ..prefrontal.mind import Mind
from ..prefrontal.mind_shown import item
from ..temporal.elsewhere import opening
from ..temporal.lines import line
from .chats import your_chats
from .stream import Stream

# How strongly each kind of thing pulls a person's wandering thoughts.
_DOING, _MEANT, _STIRRED, _PERSON, _OLD, _NOTE = 8.0, 3.0, 2.0, 1.0, 1.0, 1.0
# How many things are before a person's mind in one thought.
_PIECES = 3
_DAY = timedelta(days=1).total_seconds()
# A feeling of the last days still stirs, and an absence is long after two weeks.
_STIRS, _LONG = 3 * _DAY, 14 * _DAY
_LENGTH = 250


@dataclass(frozen=True, slots=True)
class Piece:
    weight: float
    text: str
    # Of an intention whose moment has come.
    number: int = 0


class Wandering:
    def __init__(
        self,
        db: Database,
        journal: Journal,
        mind: Mind,
        stream: Stream,
        zone: tzinfo,
    ) -> None:
        self._db = db
        self._journal = journal
        self._mind = mind
        self._stream = stream
        self._zone = zone

    def drawn(self, now: float) -> list[Piece]:
        """What is ripe is always there, the rest by chance."""
        ripe = [self._meant(held, held.number) for held in self._mind.ripe(now)]
        found = [*self._own(now), *self._of_others(now), *self._remembered(now)]
        taken = {piece.text for piece in ripe}
        found = [one for one in found if one and one.text not in taken]
        # A draw without putting back, each by its weight.
        found.sort(key=lambda one: random.random() ** (1 / one.weight), reverse=True)  # noqa: S311
        return [*ripe, *found][:_PIECES]

    def at_it(self) -> str:
        """What she is at by herself, since when and how often she came back."""
        held = self._mind.doing(0)
        if held is None:
            return ""
        since = f"{datetime.fromtimestamp(held.since, self._zone):%d.%m %H:%M}"
        times = self._stream.followed_since(held.since)
        return (
            f"{item(held, self._zone, time.time())} (you are at it since {since} "
            f"and came back to it {times} times)"
        )

    def _own(self, now: float) -> tuple[Piece | None, ...]:
        """What she is at and one thing she means to do or waits for."""
        at_it = self.at_it()
        meant = [
            held
            for held in self._mind.everything(now)
            if held.kind != "doing" and (settings.other_chats or not held.chat_id)
        ]
        return (
            Piece(_DOING, at_it) if at_it else None,
            self._meant(random.choice(meant)) if meant else None,  # noqa: S311
        )

    def _meant(self, held: Held, number: int = 0) -> Piece:
        about = your_chats(self._db, self._journal).get(held.chat_id, "for yourself")
        shown = item(held, self._zone, time.time())
        return Piece(_MEANT, f"{escape(about, quote=False)}: {shown}", number)

    def _of_others(self, now: float) -> tuple[Piece | None, ...]:
        """Of her chats: none of it where each chat is to stay by itself."""
        return (self._stirred(now),) if settings.other_chats else ()

    def _remembered(self, now: float) -> tuple[Piece | None, ...]:
        if not (settings.memory and settings.other_chats):
            return ()
        return self._person(now), self._old_talk(now), self._note()

    def _stirred(self, now: float) -> Piece | None:
        rows = self._db.rows(
            "SELECT name, what, at FROM traces WHERE at > ?", now - _STIRS
        )
        if not rows:
            return None
        fresh = [math.exp((at - now) / _DAY) for _, _, at in rows]
        number = random.choices(range(len(rows)), fresh)[0]  # noqa: S311
        name, what, _ = rows[number]
        text = escape(f"it still stirs in you, {name}: {what}", quote=False)
        return Piece(_STIRRED * fresh[number], text)

    def _person(self, now: float) -> Piece | None:
        rows = self._db.rows(
            "SELECT name, portrait FROM people p WHERE (portrait != '' OR EXISTS "
            "(SELECT 1 FROM notes WHERE user_id = p.user_id)) AND COALESCE((SELECT "
            "MAX(created_at) FROM messages WHERE sender_id = p.user_id), 0) < ? "
            "ORDER BY RANDOM() LIMIT 1",
            now - _LONG,
        )
        if not rows:
            return None
        name, portrait = rows[0]
        text = f"you have not heard from {name} for long. {portrait[:_LENGTH]}"
        return Piece(_PERSON, escape(text.strip(), quote=False))

    def _old_talk(self, now: float) -> Piece | None:
        rows = self._db.rows(
            "SELECT chat_id, id FROM messages WHERE role IN ('user', 'assistant') "
            "AND created_at < ? ORDER BY RANDOM() LIMIT 1",
            now - _DAY,
        )
        if not rows:
            return None
        chat_id, row_id = rows[0]
        talk = [message for _, message in surrounding(self._db, chat_id, row_id)]
        head = opening(chat_id, self._journal.groups(), talk)
        lines = (line(message, self._zone)[:_LENGTH] for message in talk)
        return Piece(_OLD, "\n".join((head, *lines, "</chat>")))

    def _note(self) -> Piece | None:
        rows = self._db.rows(
            "SELECT title, body FROM notes WHERE user_id IS NULL "
            "ORDER BY RANDOM() LIMIT 1"
        )
        if not rows:
            return None
        text = f"a note of yours: {' '.join(filter(None, rows[0]))[:_LENGTH]}"
        return Piece(_NOTE, escape(text, quote=False))
