"""How awake she is, and how long she has been up and how much she has done.

Only the plain facts, against what is usual for her: what she makes of them is hers.
"""

from __future__ import annotations

from datetime import datetime, tzinfo

from ...db import Database
from .rhythm import Rhythm, State

# The last message there was when she fell asleep.
UNTIL = "sleep_until"
_SLEPT = "sleep_at"
_USUAL = "usual_day"
# What is usual changes slowly: a day weighs one part of this many.
_DAYS = 7
# A day of a person awake, in seconds.
_WAKING = 16 * 3600
# A lazy day and a busy one move the pressure this far, or the clock runs away.
_LAZY, _BUSY = 0.85, 1.2
# The alertness above which each word is true.
_WORDS = ((0.75, "rested"), (0.5, "fine"), (0.2, "tired"))
_SPENT = "so tired you can hardly keep your eyes open"
_HALF_ASLEEP = "still half asleep"


class Tiredness:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone
        self.rhythm = Rhythm(db, zone, self._load)

    def slept_at(self) -> int | None:
        return self._db.mark(_SLEPT)

    def shown(self, now: float) -> str:
        state = self.rhythm.state(now)
        if state.asleep:
            since = f"{datetime.fromtimestamp(state.asleep, self._zone):%H:%M}"
            line = f"You fell asleep at {since} and have just been woken."
            return f"<your_day>{line} You are {_HALF_ASLEEP}.</your_day>"
        how = self._how(state, now)
        return f"<your_day>{self._awake(state.woke, now)} You are {how}.</your_day>"

    def rest(self, now: float) -> None:
        """She falls asleep: the day is over and becomes a part of the usual."""
        if self._db.mark(UNTIL) is not None:
            today, usual = self._written(), self._db.mark(_USUAL)
            # Rounded away from the old value, or a small change never gets there.
            step = 0 if usual is None else today - usual
            part = (abs(step) + _DAYS - 1) // _DAYS * (1 if step > 0 else -1)
            self._db.set_mark(_USUAL, today if usual is None else usual + part)
        self._db.set_mark(_SLEPT, int(now))

    def _awake(self, woke: float, now: float) -> str:
        line = f"You woke {max(0, int((now - woke) // 3600))} h ago"
        if self.slept_at() is None:
            return f"{line}."
        line = f"{line} and wrote or did {self._written()} things since."
        usual = self._db.mark(_USUAL)
        return f"{line} On a usual day it is about {usual}." if usual else line

    def _how(self, state: State, now: float) -> str:
        if self.rhythm.just_woke(state, now):
            return _HALF_ASLEEP
        alertness = self.rhythm.alertness(state, now)
        return next((word for above, word in _WORDS if alertness > above), _SPENT)

    def _load(self, awake_for: float) -> float:
        """More done than usual by this time of the day tires her sooner."""
        usual = self._db.mark(_USUAL)
        if not usual:
            return 1.0
        load = 1 + self._written() / usual - min(1.0, awake_for / _WAKING)
        return min(_BUSY, max(_LAZY, load))

    def _written(self) -> int:
        """Messages of hers since she slept, and what she did by herself."""
        rows = self._db.rows(
            "SELECT (SELECT COUNT(*) FROM messages WHERE id > ? AND role = 'assistant')"
            " + (SELECT COUNT(*) FROM thoughts WHERE pull != '' AND at > ?)",
            self._db.mark(UNTIL) or 0,
            self._db.mark(_SLEPT) or 0,
        )
        return int(rows[0][0])
