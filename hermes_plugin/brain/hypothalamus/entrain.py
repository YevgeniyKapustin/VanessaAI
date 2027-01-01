"""What sets her inner clock. Light and people set a person's; she has no light."""

from __future__ import annotations

import cmath
import math
from datetime import datetime, timedelta, tzinfo

from ...db import Database

# The hour of a person's clock that keeps them awake the most.
USUAL_PEAK = 17.0
# How far people can move it from there, in hours.
_REACH = 3.0
# The talk of the last days that counts, and how much of it says anything.
_DAYS, _FEW = timedelta(days=14).total_seconds(), 50


def moved(db: Database, zone: tzinfo, peak: float, since: float) -> float:
    """``peak`` towards where people pull it, at most an hour a day."""
    step = min(1.0, max(0.0, since / 86400))
    ahead = _wanted(db, zone, datetime.now(zone).timestamp()) - peak
    return peak + min(step, max(-step, ahead))


def _wanted(db: Database, zone: tzinfo, now: float) -> float:
    """Towards the mean hour of their messages, the more the closer together."""
    rows = db.rows(
        "SELECT created_at FROM messages WHERE role = 'user' AND created_at > ?",
        now - _DAYS,
    )
    if len(rows) < _FEW:
        return USUAL_PEAK
    times = [datetime.fromtimestamp(at, zone) for (at,) in rows]
    turns = (math.tau * (t.hour + t.minute / 60) / 24 for t in times)
    mean = sum(cmath.exp(1j * turn) for turn in turns) / len(times)
    ahead = (cmath.phase(mean) * 24 / math.tau - USUAL_PEAK + 12) % 24 - 12
    return USUAL_PEAK + min(_REACH, max(-_REACH, ahead * abs(mean)))
