"""What an answer of hers changes in what she holds in mind; the rest stays.

Only DONE removes. What she writes in an answer always stands.
"""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime, tzinfo

from ...core.moments import moment_ahead
from ...spinal_cord.reach import begins
from ..hippocampus.intentions import Held, Intentions
from ..hippocampus.stems import told
from .thought_shape import Line, Thought
from .thought_values import plain, referred

_LENGTH = 300
# When so much of an item is told again, it is the same thing in other words. What is
# left of a work is told anew each time, and its steps and numbers are others. A line
# about one half of an item leaves it as it is, or the other half would be lost.
_SAME, _SAME_WORK = 0.6, 0.4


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
        self._left(thought.left)
        ahead = tuple(self._line("mean", line) for line in thought.ahead)
        waiting = tuple(self._line("wait", line) for line in thought.waiting)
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

    def _left(self, left: str) -> None:
        """Work she goes on with is promised: it stays till it is done, also when the
        next turn never comes or takes up something else."""
        number, what = referred(left)
        if not what:
            return
        held = [h for h in self._memory.of(self._chat, self._now) if h.kind == "mean"]
        old = [h for h in held if h.number == number] or [
            h for h in held if told(h.what, what) >= _SAME_WORK
        ]
        if old:
            self._change(old[0], "mean", what, 0.0)
        else:
            self._memory.add(self._new("mean", what))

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
        new = self._new(kind, _joined(what, words), moment)
        held = self._memory.of(self._chat, self._now)
        found = [h for h in held if h.kind == kind and self._same(h, new, what)]
        if not found:
            self._memory.add(new)
            return
        same, *doubles = found
        for double in doubles:
            self._memory.drop(double.number)
        # In fewer of the same words it is no news, in others it is how she sees it now.
        whole = same.what if _within(what, same.what) else what
        self._change(same, kind, _joined(whole, words), moment)

    def _same(self, held: Held, new: Held, what: str) -> bool:
        if _within(held.what, what) or _within(what, held.what):
            return True
        # On another day or with another number it is another thing.
        if held.moment and new.moment and held.moment != new.moment:
            return False
        return _numbers(held.what) == _numbers(what) and told(held.what, what) >= _SAME

    def _change(self, held: Held, kind: str, what: str, moment: float) -> None:
        # Copied as she was shown it, it is the same to a letter.
        what = held.what if plain(held.what) == what else what
        new = replace(held, kind=kind, what=what, at=self._now)
        # The same moment again is the old one: it came up already, or is to come.
        if moment and self._full(moment) != self._full(held.moment):
            new = replace(new, moment=moment, rings=self._rings(kind, moment))
        elif not held.moment:
            new = replace(new, rings=self._rings(kind, 0.0))
        self._memory.change(new)

    def _new(self, kind: str, what: str, moment: float = 0.0) -> Held:
        rings = self._rings(kind, moment)
        return Held(self._chat, kind, what, self._now, self._now, moment, rings)

    def _rings(self, kind: str, moment: float) -> int:
        """What people wait for does not let go of her. Her own wishes do, they come
        back when she is bored."""
        if moment:
            return int(moment > self._now)
        return int(kind == "mean" and begins(self._chat))

    def _full(self, moment: float) -> str:
        if not moment:
            return ""
        return f"{datetime.fromtimestamp(moment, self._zone):%Y-%m-%d %H:%M}"


def _joined(what: str, words: str) -> str:
    parts = (what, words) if words and words not in what else (what,)
    return ", ".join(parts)[:_LENGTH]


def _within(one: str, other: str) -> bool:
    """All the words of one are in the other, case and punctuation aside."""
    first, second = (set(re.findall(r"\w+", text.casefold())) for text in (one, other))
    return first <= second if first and second else one == other


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\b\d+\b", text))
