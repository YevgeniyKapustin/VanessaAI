"""What an answer of hers changes in what she holds in mind; the rest stays.

Only DONE removes. What she writes in an answer always stands.
"""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime, tzinfo

from ...core.moments import moment_ahead
from ..hippocampus.intentions import Held, Intentions
from .thought_shape import Line, Thought
from .thought_values import plain

_LENGTH = 300


class Keeping:
    """One answer going into her memory of one chat."""

    def __init__(
        self, memory: Intentions, chat_id: int, zone: tzinfo, now: float
    ) -> None:
        self._memory = memory
        self._chat = chat_id
        self._zone = zone
        self._now = now

    def keep(self, thought: Thought) -> Thought:
        """The thought as she wrote it, its moments as full dates."""
        done = self._done(thought)
        self._doing(thought.doing)
        ahead = tuple(self._line("mean", line) for line in thought.ahead)
        waiting = tuple(self._line("wait", line) for line in thought.waiting)
        for held in self._memory.before_eyes(self._chat, self._now):
            self._memory.seen(held.number, self._now)
        return replace(thought, ahead=ahead, waiting=waiting, done=done)

    def _done(self, thought: Thought) -> tuple[int, ...]:
        # Written anew in the same answer: changed, not removed.
        anew = {line.number for line in (*thought.ahead, *thought.waiting)}
        found = tuple(n for n in thought.done if self._memory.find(n, self._now))
        for number in set(found) - anew:
            self._memory.drop(number)
        return found

    def _doing(self, what: str | None) -> None:
        if what is None:
            return
        held = self._memory.of(self._chat, self._now)
        old = next((h for h in held if h.kind == "doing"), None)
        if what:
            self._at(old, what)
            return
        if old:
            self._memory.drop(old.number)

    def _at(self, old: Held | None, what: str) -> None:
        """There is one thing she is at."""
        if old is None:
            self._memory.add(self._new("doing", what))
            return
        what = old.what if plain(old.what) == what else what
        since = old.since if old.what == what else self._now
        self._memory.change(replace(old, what=what, since=since, at=self._now))

    def _line(self, kind: str, line: Line) -> Line:
        moment = moment_ahead(line.when, self._zone, self._now) or 0.0
        # «In the evening» is no moment, but she said it.
        words = "" if moment else line.when
        referred = self._memory.find(line.number, self._now) if line.number else None
        if referred:
            self._change(referred, kind, _joined(line.what, words), moment)
        else:
            self._meant(kind, line.what, words, moment)
        number = line.number if referred else 0
        return replace(line, when=self._full(moment) or line.when, number=number)

    def _meant(self, kind: str, what: str, words: str, moment: float) -> None:
        """The same thing in other words is the item she has, not a second one."""
        held = self._memory.of(self._chat, self._now)
        same = next((h for h in held if h.kind == kind and _same(h.what, what)), None)
        if same is None:
            new = self._new(kind, _joined(what, words))
            self._memory.add(replace(new, moment=moment, rings=int(moment > self._now)))
            return
        longer = max((same.what, what), key=len)
        self._change(same, kind, _joined(longer, words), moment)

    def _change(self, held: Held, kind: str, what: str, moment: float) -> None:
        # Copied as she was shown it, it is the same to a letter.
        what = held.what if plain(held.what) == what else what
        new = replace(held, kind=kind, what=what, at=self._now)
        # The same moment again is the old one: it came up already, or is to come.
        if moment and self._full(moment) != self._full(held.moment):
            new = replace(new, moment=moment, rings=int(moment > self._now))
        self._memory.change(new)

    def _new(self, kind: str, what: str) -> Held:
        return Held(self._chat, kind, what, since=self._now, at=self._now)

    def _full(self, moment: float) -> str:
        if not moment:
            return ""
        return f"{datetime.fromtimestamp(moment, self._zone):%Y-%m-%d %H:%M}"


def _joined(what: str, words: str) -> str:
    parts = (what, words) if words and words not in what else (what,)
    return ", ".join(parts)[:_LENGTH]


def _same(one: str, other: str) -> bool:
    """All the words of one are in the other, case and punctuation aside."""
    first, second = (set(re.findall(r"\w+", text.casefold())) for text in (one, other))
    if not first or not second:
        return one == other
    return first <= second or second <= first
