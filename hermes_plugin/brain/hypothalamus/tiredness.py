"""How long she has been up and how much she has talked since she slept.

Only the plain facts, against what is usual for her: what she makes of them is hers.
"""

from __future__ import annotations

from ...db import Database

# The last message there was when she fell asleep.
UNTIL = "sleep_until"
_SLEPT = "sleep_at"
_USUAL = "usual_day"
# What is usual changes slowly: a day weighs one part of this many.
_DAYS = 7
_HOUR = 3600


class Tiredness:
    def __init__(self, db: Database) -> None:
        self._db = db

    def slept_at(self) -> int | None:
        return self._db.mark(_SLEPT)

    def shown(self, now: float) -> str:
        slept = self.slept_at()
        if slept is None:
            return ""
        hours, written = max(0, int((now - slept) // _HOUR)), self._written()
        usual = self._db.mark(_USUAL)
        line = f"You slept {hours} h ago and wrote {written} messages since."
        if usual:
            line += f" On a usual day it is about {usual}."
        return f"<your_day>{line}</your_day>"

    def rest(self, now: float) -> None:
        """She falls asleep: the day is over and becomes a part of the usual."""
        if self._db.mark(UNTIL) is not None:
            today, usual = self._written(), self._db.mark(_USUAL)
            # Rounded away from the old value, or a small change never gets there.
            step = 0 if usual is None else today - usual
            part = (abs(step) + _DAYS - 1) // _DAYS * (1 if step > 0 else -1)
            self._db.set_mark(_USUAL, today if usual is None else usual + part)
        self._db.set_mark(_SLEPT, int(now))

    def _written(self) -> int:
        rows = self._db.rows(
            "SELECT COUNT(*) FROM messages WHERE id > ? AND role = 'assistant'",
            self._db.mark(UNTIL) or 0,
        )
        return int(rows[0][0])
