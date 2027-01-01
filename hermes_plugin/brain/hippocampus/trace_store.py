"""The traces as they lie: what stirred in her, about whom, how strongly and when.

Which of them are before her eyes is worked out here, so that a thing shown in one
place is not told again in another.
"""

from __future__ import annotations

import time
from collections.abc import Collection, Iterable
from dataclasses import dataclass

from ...config.settings import settings
from ...db import Database
from ...spinal_cord.signal import Signal
from .fading import ALIVE, age_of, held, level

FELT, CAME_OUT, SLIPPED = "felt", "came_out", "slipped"
# A past one comes back with its person while so much of it is held.
_BACK = 1.5
# And below this it is gone for good, but not before her mood is done with it.
_FORGOTTEN = 0.5
MOOD_SPAN = 14 * 86400
# No live feeling is older: the strongest one is over in 17 hours.
_LIVE_AT_MOST = 86400
# People shown at once, and how much of the words a trace came from stays.
_SHOWN, _SAID = 5, 250
_COLUMNS = "id, kind, chat_id, user_id, name, what, at, strength, said, sign"


@dataclass(frozen=True, slots=True)
class Trace:
    id: int
    kind: str
    chat_id: int
    user_id: int
    name: str
    what: str
    at: float
    strength: int
    said: str
    # Pleasant 1, unpleasant -1, neither 0.
    sign: int = 0

    def level(self, now: float) -> float:
        return level(self.strength, now - self.at)

    def back(self, now: float) -> float:
        return self.strength * held(now - self.at, self.strength)


def leave(db: Database, kind: str, message: Signal, felt: tuple[str, int, int]) -> None:
    """``felt``: what, how strongly and how pleasant."""
    what, strength, sign = felt
    now = time.time()
    db.write(
        "INSERT INTO traces "
        "(kind, chat_id, user_id, name, what, at, strength, said, sign) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        kind,
        message.chat_id,
        message.sender_id,
        message.sender_name,
        what,
        now,
        strength,
        message.text[:_SAID],
        sign,
    )
    for number in range(1, 6):
        gone = now - max(age_of(_FORGOTTEN / number, number), MOOD_SPAN)
        db.write("DELETE FROM traces WHERE strength = ? AND at < ?", number, gone)


def select(db: Database, where: str, *params: object) -> list[Trace]:
    sql = f"SELECT {_COLUMNS} FROM traces WHERE {where}"  # noqa: S608 - constants only
    return [Trace(*row) for row in db.rows(sql, *params)]


def alive(db: Database, now: float) -> list[Trace]:
    """Every trace of a feeling that is still on, in any chat."""
    found = select(db, "at > ?", now - _LIVE_AT_MOST)
    return [trace for trace in found if trace.level(now) >= ALIVE]


def only_chat(chat_id: int) -> int | None:
    """The one chat she may look in; None: all of them, as when she is by herself."""
    return None if settings.other_chats or not chat_id else chat_id


def before_eyes(
    db: Database, kind: str, chat_id: int, persons: Collection[int], now: float
) -> tuple[list[Trace], list[Trace]]:
    """What is on now, the strongest first, and what these people bring back."""
    only = only_chat(chat_id)
    on = [t for t in alive(db, now) if t.kind == kind and only in (None, t.chat_id)]
    strongest = _one_each(sorted(on, key=lambda t: (-t.level(now), -t.at)))
    return strongest[:_SHOWN], _come_back(db, kind, only, persons, now)


def _come_back(
    db: Database, kind: str, only: int | None, persons: Collection[int], now: float
) -> list[Trace]:
    # Of nobody: her own never comes back with a person.
    persons = tuple(filter(None, persons))
    if not persons:
        return []
    marks = ", ".join("?" for _ in persons)
    past = select(
        db,
        f"kind = ? AND user_id IN ({marks}) AND (? IS NULL OR chat_id = ?)",
        kind,
        *persons,
        only,
        only,
    )
    over = [t for t in past if can_come_back(t, now)]
    return _one_each(sorted(over, key=lambda t: (-t.back(now), -t.at)))


def _one_each(traces: Iterable[Trace]) -> list[Trace]:
    """The first of each person."""
    found: dict[int, Trace] = {}
    for trace in traces:
        found.setdefault(trace.user_id, trace)
    return list(found.values())


def can_come_back(trace: Trace, now: float) -> bool:
    return trace.level(now) < ALIVE and trace.back(now) >= _BACK
