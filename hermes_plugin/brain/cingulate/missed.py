"""Somebody who comes to her mind because they have long been silent.

One she is warm to she misses once they are silent far longer than they used to
be. Anybody else comes to mind as rarely as an old talk does.
"""

from __future__ import annotations

import random

from ...db import Database
from ..amygdala import attitude
from ..temporal.people.accounts import accounts

_DAY = 86400
# Without warmth an absence is long after two weeks.
_LONG = 14 * _DAY
# How often they used to talk is taken from so much of their last talk.
_USED_TO = 90 * _DAY
# Nobody is missed under so many of their usual gaps.
_GAPS = 3
_MOST = 3.0


def missed(db: Database, now: float) -> tuple[float, str, str] | None:
    """One of them: how strongly, the name and the portrait."""
    found = away(db, now)
    if not found:
        return None
    return random.choices(found, [one[0] for one in found])[0]  # noqa: S311


def away(db: Database, now: float) -> list[tuple[float, str, str]]:
    """Everybody whose silence may bring them to her mind."""
    people = db.rows(
        "SELECT user_id, name, portrait, warmth, warmed FROM people p "
        "WHERE portrait != '' OR EXISTS "
        "(SELECT 1 FROM notes WHERE user_id = p.user_id)"
    )
    found = []
    for user_id, name, portrait, warmth, warmed in people:
        weight = _weight(db, user_id, attitude.held(warmth, warmed), now)
        if weight:
            found.append((weight, name, portrait))
    return found


def _weight(db: Database, user_id: int, warmth: float, now: float) -> float:
    """0 when they do not come to mind."""
    # Silent from one account and talking from another is not silent.
    sql = "SELECT MAX(created_at) FROM messages WHERE sender_id = ?"
    heard = [db.rows(sql, one)[0][0] or 0 for one in accounts(db, user_id)]
    last = max(heard)
    gap = _usual_gap(db, user_id, last) if last and warmth >= attitude.LIKES else None
    if gap is None:
        return 1.0 if last < now - _LONG else 0.0
    gaps = (now - last) / gap
    return min(_MOST, 1 + warmth * gaps / _GAPS) if gaps >= _GAPS else 0.0


def _usual_gap(db: Database, user_id: int, last: float) -> float | None:
    """Between days with their talk, at least a day; None after a single day."""
    days, first = db.rows(
        "SELECT COUNT(DISTINCT CAST(created_at / 86400 AS INTEGER)), MIN(created_at) "
        "FROM messages WHERE sender_id = ? AND created_at > ?",
        user_id,
        last - _USED_TO,
    )[0]
    return max(_DAY, (last - first) / (days - 1)) if days > 1 else None
