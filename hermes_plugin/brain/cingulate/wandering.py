"""Where her thoughts wander when nobody asks anything of her: the default mode.

A few pieces of her own life come to mind at random, what weighs more to her more
often. No model is asked for it.
"""

from __future__ import annotations

import random
import time
from dataclasses import replace
from datetime import datetime, timedelta, tzinfo
from html import escape

from ...config.settings import settings
from ...db import Database
from ..basal_ganglia import habits
from ..brainstem.tone import Tone
from ..hippocampus.forgetting import UNUSED
from ..hippocampus.gist import gist
from ..hippocampus.intentions import Held
from ..hippocampus.journal import Journal
from ..hippocampus.old_talk import surrounding
from ..prefrontal.mind import Mind
from ..prefrontal.mind_shown import item
from ..temporal.elsewhere import opening
from ..temporal.lines import line
from .chats import your_chats
from .missed import missed
from .own_words import own_words
from .piece import Piece
from .stirred import reacted, stirred
from .stream import Stream
from .unread import unread

# How strongly each kind of thing pulls a person's wandering thoughts.
_DOING, _MEANT, _OLD, _NOTE = 8.0, 3.0, 1.0, 1.0
# How many things are before a person's mind in one thought.
_PIECES = 3
_DAY = timedelta(days=1).total_seconds()
_LENGTH = 250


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

    def drawn(self, now: float, tone: Tone) -> list[Piece]:
        """What is ripe is always there, the rest by chance."""
        ripe = [self._meant(held, held.number) for held in self._mind.ripe(now)]
        found = [
            *(self._pulled(one, tone) for one in self._own(now)),
            *self._of_others(now, tone),
            *self._remembered(now),
        ]
        taken = {piece.text for piece in ripe}
        found = [one for one in found if one and one.text not in taken]
        # A draw without putting back, each by its weight.
        found.sort(key=lambda one: random.random() ** (1 / one.weight), reverse=True)  # noqa: S311
        return [*ripe, *found][:_PIECES]

    def promised(self, now: float) -> Piece | None:
        held = self._mind.promised(now)
        if held is None:
            return None
        piece = self._meant(held, held.number)
        text = f"your hands are free, and there is still this. {piece.text}"
        return replace(piece, text=text)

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
        found = (
            Piece(_DOING, at_it) if at_it else None,
            self._meant(random.choice(meant)) if meant else None,  # noqa: S311
        )
        return tuple(self._stale(one) if one else None for one in found)

    def _stale(self, piece: Piece) -> Piece:
        """What has come over and over in the last hours draws her less."""
        times = self._stream.lately(piece.text)
        return replace(piece, weight=piece.weight / (1 + times / 2))

    def _pulled(self, piece: Piece | None, tone: Tone) -> Piece | None:
        """What points to a chat weighs by how writing there first has gone."""
        if piece is None or not (piece.chat or piece.at):
            return piece
        pull = habits.lean(self._db, "first", piece.chat or piece.at, tone)
        return replace(piece, weight=piece.weight * (1 + 0.5 * pull))

    def _meant(self, held: Held, number: int = 0) -> Piece:
        about = your_chats(self._db, self._journal).get(held.chat_id, "for yourself")
        shown = item(held, self._zone, time.time())
        text = f"{escape(about, quote=False)}: {shown}"
        return Piece(_MEANT, text, number, at=held.chat_id)

    def _of_others(self, now: float, tone: Tone) -> tuple[Piece | None, ...]:
        """Of her chats: none of it where each chat is to stay by itself."""
        if not settings.other_chats:
            return ()
        return (
            stirred(self._db, self._zone, now, tone),
            reacted(self._db, now, tone),
            self._pulled(unread(self._db, self._journal, self._zone, now), tone),
            own_words(self._db, self._journal, self._zone, now, tone),
        )

    def _remembered(self, now: float) -> tuple[Piece | None, ...]:
        if not (settings.memory and settings.other_chats):
            return ()
        return self._person(now), self._old_talk(now), self._note()

    def _person(self, now: float) -> Piece | None:
        found = missed(self._db, now)
        if found is None:
            return None
        weight, name, portrait = found
        text = f"you have not heard from {name} for long. {portrait[:_LENGTH]}"
        return Piece(weight, escape(text.strip(), quote=False))

    def _old_talk(self, now: float) -> Piece | None:
        rows = self._db.rows(
            "SELECT chat_id, id FROM messages WHERE role IN ('user', 'assistant') "
            "AND created_at < ? ORDER BY RANDOM() LIMIT 1",
            now - _DAY,
        )
        if not rows:
            return None
        chat_id, row_id = rows[0]
        near = dict(surrounding(self._db, chat_id, row_id))
        talk = list(near.values())
        head = opening(chat_id, self._journal.groups(), talk)
        head, talk = gist(self._db, chat_id, head, talk, near[row_id])
        lines = (line(message, self._zone) for message in talk)
        text = "\n".join(("an old talk comes back to you:", head, *lines, "</chat>"))
        return Piece(_OLD, text)

    def _note(self) -> Piece | None:
        rows = self._db.rows(
            "SELECT title, body FROM notes WHERE user_id IS NULL "
            "AND ? - recalled <= ? * strength ORDER BY RANDOM() LIMIT 1",
            time.time(),
            UNUSED,
        )
        if not rows:
            return None
        text = f"a note of yours: {' '.join(filter(None, rows[0]))[:_LENGTH]}"
        return Piece(_NOTE, escape(text, quote=False))
