"""Notes fade unused and grow strong by use, as memories do.

Nothing is deleted for being forgotten: it only stops coming by itself.
"""

from __future__ import annotations

import time
from collections.abc import Iterable

from ...db import Database
from . import trace_store
from .fading import age_of, held

# A note held less than this does not come by itself.
_COMES = 0.2
# One that comes back after long grows so many times its strength.
_GROWTH = 2
# Past this age, times its strength, a note is not held well enough to come.
UNUSED = age_of(_COMES, 1)


def now_held(recalled: float, strength: float) -> float:
    return held(time.time() - recalled, strength)


def comes(part: float) -> bool:
    return part >= _COMES


def new_strength(db: Database, chat_id: int) -> float:
    """What she felt there just now makes a moment stay better."""
    now = time.time()
    felt = (
        trace.level(now)
        for trace in trace_store.alive(db, now)
        if trace.chat_id == chat_id and trace.kind == trace_store.FELT
    )
    return 1 + max(felt, default=0.0)


def grow(db: Database, numbers: Iterable[int]) -> None:
    """These came to mind: the longer they had not, the more each grows."""
    now = time.time()
    for number in set(numbers):
        rows = db.rows("SELECT strength, recalled FROM notes WHERE id = ?", number)
        for strength, recalled in rows:
            gain = _GROWTH * strength * (1 - held(now - recalled, strength))
            db.write(
                "UPDATE notes SET strength = ?, recalled = ? WHERE id = ?",
                strength + gain,
                now,
                number,
            )


def trim(db: Database, user_id: int | None, chat_id: int, limit: int) -> None:
    """Where the notes are over the limit, the least held go."""
    db.write(
        "DELETE FROM notes WHERE id IN ("
        "SELECT id FROM notes WHERE user_id IS ?1 AND chat_id = ?2 "
        "ORDER BY (?3 - recalled) / strength, id DESC LIMIT -1 OFFSET ?4)",
        user_id,
        chat_id,
        time.time(),
        limit,
    )
