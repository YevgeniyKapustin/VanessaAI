"""How awake she is, and how much she has done today.

She gets it as a person does, as a feeling and not as news: a word, and nothing at all
while she is well. Told with its hours it came back as the answer itself, and she and
another bot both told everybody that they had just woken (seen live, 2027-01-02).
"""

from __future__ import annotations

from datetime import datetime, tzinfo

from ...db import Database
from .rhythm import Rhythm, State

# The last message there was when she fell asleep.
UNTIL = "sleep_until"
_SLEPT = "sleep_at"
_USUAL = "usual_day"
# Tool calls of hers since she slept, and how many make one thing done.
_CALLS, _CALLS_IN_ONE = "tool_calls", 5
# From this far from even her mood is told, and from this far as very.
_MOODY, _VERY = 0.25, 0.6
# What is usual changes slowly: a day weighs one part of this many.
_DAYS = 7
# A day of a person awake, in seconds.
_WAKING = 16 * 3600
# A lazy day and a busy one move the pressure this far, or the clock runs away.
_LAZY, _BUSY = 0.85, 1.2
# The alertness above which each word is true; rested is not felt.
_WORDS = ((0.5, ""), (0.2, "tired"))
_SPENT = "so tired that every word is an effort"
_HALF_ASLEEP, _SLEEPY = "half asleep", "sleepy"


class Tiredness:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone
        self.rhythm = Rhythm(db, zone, self._load)

    def slept_at(self) -> int | None:
        return self._db.mark(_SLEPT)

    def alertness(self, now: float) -> float:
        """Of her rhythm; woken in her sleep she has half of it."""
        state = self.rhythm.state(now)
        value = self.rhythm.alertness(state, now)
        halved = state.asleep and not self.rhythm.just_woke(state, now)
        return value / 2 if halved else value

    def shown(self, now: float, mood: float = 0.0) -> str:
        """Empty when there is nothing to feel."""
        felt = (self._how(self.rhythm.state(now), now), _mood_word(mood))
        words = ", ".join(filter(None, felt))
        return f"<how_you_are>{words}</how_you_are>" if words else ""

    def hours(self, now: float) -> str:
        """When she woke or fell asleep: she knows it when somebody asks."""
        state = self.rhythm.state(now)
        at = datetime.fromtimestamp(state.asleep or state.woke, self._zone)
        return f'you_{"fell_asleep" if state.asleep else "woke"}="{at:%H:%M}"'

    def worked(self) -> None:
        """A tool call of hers: work tires as talk does."""
        self._db.write(
            "INSERT INTO marks VALUES (?, 1) "
            "ON CONFLICT (name) DO UPDATE SET value = value + 1",
            _CALLS,
        )

    def rest(self, now: float) -> None:
        """She falls asleep: the day is over and becomes a part of the usual."""
        if self._db.mark(UNTIL) is not None:
            today, usual = self._written(), self._db.mark(_USUAL)
            # Rounded away from the old value, or a small change never gets there.
            step = 0 if usual is None else today - usual
            part = (abs(step) + _DAYS - 1) // _DAYS * (1 if step > 0 else -1)
            self._db.set_mark(_USUAL, today if usual is None else usual + part)
        self._db.set_mark(_SLEPT, int(now))
        self._db.set_mark(_CALLS, 0)

    def _how(self, state: State, now: float) -> str:
        if state.asleep:
            return _SLEEPY if self.rhythm.up(state, now) else _HALF_ASLEEP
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
        """Messages of hers since she slept, what she did by herself and with tools."""
        rows = self._db.rows(
            "SELECT (SELECT COUNT(*) FROM messages WHERE id > ? AND role = 'assistant')"
            " + (SELECT COUNT(*) FROM thoughts WHERE pull != '' AND at > ?)",
            self._db.mark(UNTIL) or 0,
            self._db.mark(_SLEPT) or 0,
        )
        return int(rows[0][0]) + (self._db.mark(_CALLS) or 0) // _CALLS_IN_ONE


def _mood_word(mood: float) -> str:
    if abs(mood) < _MOODY:
        return ""
    very = "very " if abs(mood) >= _VERY else ""
    return f"in a {very}{'good' if mood > 0 else 'low'} mood"
