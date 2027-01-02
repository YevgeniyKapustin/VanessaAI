"""What a moment leaves in her: a trace with a strength, and how she reads it.

The regions that make a trace say what it means: `amygdala/feelings.py` a feeling,
`accumbens/outcomes.py` how something came out. It fades by its strength, comes back
with its person, and in the night she sees those of the day.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection
from datetime import datetime, tzinfo
from html import escape

from ...core.side_lines import leading_sign, split_felt, take_line
from ...db import Database
from ...spinal_cord.signal import Signal, is_group
from . import trace_store

_OF_DAY = 40
# A line with the number at its end, and of it what she keeps.
_LINE, _WHAT = 300, 120
# From this level she feels it strongly, under that one faintly.
_STRONGLY, _FAINTLY = 3, 1

# What it was, how strong, from 1 to 5, and how pleasant: 1, -1 or 0.
type Felt = tuple[str, int, int]


class Traces:
    def __init__(
        self,
        db: Database,
        zone: tzinfo,
        kind: str,
        teach: Callable[[Signal, Felt], None],
    ) -> None:
        """``teach``: what a new trace does at once."""
        self._teach = teach
        self._db = db
        self._zone = zone
        self._kind = kind

    def take(
        self, message: Signal, answer: str, word: str, otherwise: int = 0
    ) -> tuple[str, str, int]:
        """Keeps what the line on ``word`` says: the answer without that line, what it
        says and its sign. ``otherwise``: the sign of one that names none."""
        rest, said = take_line(answer, word, _LINE)
        what, strength, sign = split_felt(said)
        what = what[:_WHAT]
        if self._kind == trace_store.CAME_OUT:
            sign = sign or leading_sign(what)
        sign = sign or otherwise
        if what:
            felt = (what, strength, sign)
            trace_store.leave(self._db, self._kind, message, felt)
            self._teach(message, felt)
        return rest, what, sign if what else 0

    def lines(self, chat_id: int, persons: Collection[int]) -> str:
        """For a talk in this chat with these people; 0: for her alone."""
        now = time.time()
        on, back = trace_store.before_eyes(self._db, self._kind, chat_id, persons, now)
        shown = [
            self._line(trace, chat_id, _clock, strength_word(trace.level(now)))
            for trace in on
        ]
        shown += [self._line(trace, chat_id, _day, "") for trace in back]
        return "\n".join(shown)

    def since(self, moment: float) -> str:
        found = trace_store.select(
            self._db,
            "kind = ? AND at > ? ORDER BY id DESC LIMIT ?",
            self._kind,
            moment,
            _OF_DAY,
        )
        return "\n".join(self._line(t, 0, _clock, "") for t in reversed(found))

    def _line(self, trace: trace_store.Trace, here: int, moment, how: str) -> str:
        where = "" if trace.chat_id == here else place(trace.chat_id)
        when = moment(datetime.fromtimestamp(trace.at, self._zone))
        who = escape(trace.name, quote=False)
        return f"- {when}, {who}{where}{how}: {escape(trace.what, quote=False)}"


def _clock(moment: datetime) -> str:
    return f"{moment:%H:%M}"


def _day(moment: datetime) -> str:
    """A feeling that is over comes back marked as of its day."""
    return f"back from {moment:%d.%m}"


def strength_word(level: float) -> str:
    if level >= _STRONGLY:
        return ", strongly"
    return ", faintly" if level < _FAINTLY else ""


def place(chat_id: int) -> str:
    # Of her own there is no chat.
    if not chat_id:
        return ""
    return " (in a group)" if is_group(chat_id) else " (in private)"


def block(name: str, opening: str, lines: str) -> str:
    """A part of her prompt; nothing when there is nothing to show."""
    if not lines:
        return ""
    return "\n".join(filter(None, (f"<{name}>", opening, lines, f"</{name}>")))
