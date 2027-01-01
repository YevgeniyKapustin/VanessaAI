"""What she holds in mind: what she does, means to do and waits for.

She writes it anew with every answer (`thought.py`) and with every message she sends by
herself (`mind_notes.py`). She holds it while she thinks; between the talks it lies in
`hippocampus/intentions.py` and comes back with the chat, with the person or at its
moment. What she does about it is hers.
"""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import datetime, tzinfo
from html import escape

from ...core.moments import moment_ahead
from ...db import Database
from ...spinal_cord.signal import is_group
from ..hippocampus.intentions import Elsewhere, Held, Intentions
from .thought import Thought

# A mind holds only a few things at once.
_OTHERS = 2


class Mind:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._memory = Intentions(db)
        self._zone = zone

    def keep(self, chat_id: int, thought: Thought) -> Thought:
        """A line she did not write stays as it was. The thought with all lines."""
        now = time.time()
        old = self._memory.of(chat_id, now)
        ahead, moment = self._meant(thought, old, now)
        new = replace(
            old,
            doing=old.doing if thought.doing is None else thought.doing,
            waiting=old.waiting if thought.waiting is None else thought.waiting,
            at=now,
        )
        # The same again is the old one: it came up already, or is still to come.
        if (ahead, moment) != (old.ahead, old.moment):
            new = replace(new, ahead=ahead, moment=moment, rings=int(moment > now))
        self._memory.keep(new)
        return replace(
            thought,
            doing=new.doing,
            ahead=new.ahead,
            when=self._when(new),
            waiting=new.waiting,
        )

    def _meant(self, thought: Thought, old: Held, now: float) -> tuple[str, float]:
        moment = moment_ahead(thought.when, self._zone, now) or 0.0
        if thought.ahead is None:
            return old.ahead, (moment or old.moment) if old.ahead else 0.0
        if not thought.ahead:
            return "", 0.0
        if thought.ahead == old.ahead and not thought.when:
            return old.ahead, old.moment
        # «In the evening» is no moment, but she said it.
        words = "" if moment else thought.when
        return ", ".join(filter(None, (thought.ahead, words))), moment

    def shown(self, chat_id: int) -> str:
        """For a talk in this chat."""
        held = self._memory.of(chat_id, time.time())
        when = f". WHEN: {self._when(held)}" if held.moment else ""
        lines = (
            ("DOING", held.doing),
            ("MEAN TO", held.ahead and held.ahead + when),
            ("WAITING FOR", held.waiting),
        )
        block = "\n".join(f"{word}: {_plain(what)}" for word, what in lines if what)
        if not block:
            return ""
        since = self._short(held.at)
        return f'<in_your_mind since="{since}">\n{block}\n</in_your_mind>'

    def besides(self, chat_id: int, person: int) -> str:
        """For any talk: the nearest of what she means to do in her other chats."""
        found = self._memory.besides(chat_id, person, time.time(), _OTHERS)
        if not found:
            return ""
        lines = "\n".join(
            f"- {_place(other)}{self._for(other.held)}: {_plain(other.held.ahead)}"
            for other in found
        )
        return f"<you_also_mean_to>\n{lines}\n</you_also_mean_to>"

    def lines(self, chat_id: int) -> list[str]:
        """For her free time."""
        held = self._memory.of(chat_id, time.time())
        lines = (
            ("you were at", held.doing),
            (f"you mean to do there{self._for(held)}", held.ahead),
            ("you wait there for", held.waiting),
        )
        since = self._short(held.at)
        return [f"{w}: {_plain(what)} (since {since})" for w, what in lines if what]

    def due(self, now: float) -> bool:
        """She meant to do something by now and has not thought of it since."""
        return bool(self._memory.ripe(now))

    def take(self, now: float) -> str:
        """For a free time that begins: what its moment brings up, and only once."""
        found = self._memory.ripe(now)
        for held in found:
            self._memory.came_up(held.chat_id)
        lines = "\n".join(
            f"- in {held.chat_id}{self._for(held)}: {_plain(held.ahead)}"
            for held in found
        )
        opening = "You meant to do it in your chats by now."
        return f"<its_time>\n{opening}\n{lines}\n</its_time>" if lines else ""

    def _when(self, held: Held) -> str:
        if not held.moment:
            return ""
        return f"{datetime.fromtimestamp(held.moment, self._zone):%Y-%m-%d %H:%M}"

    def _for(self, held: Held) -> str:
        return f", for {self._short(held.moment)}" if held.moment else ""

    def _short(self, at: float) -> str:
        return f"{datetime.fromtimestamp(at, self._zone):%d.%m %H:%M}"


def _place(other: Elsewhere) -> str:
    if is_group(other.held.chat_id):
        return f"in the group «{_plain(other.title or 'untitled')}»"
    return f"in private with {_plain(other.person or '?')}"


def _plain(text: str) -> str:
    return escape(text, quote=False)
