"""What her deeds have taught her: what went well draws her, what went badly holds.

Learning by the error of what she is used to (Rescorla-Wagner) with two cues,
everywhere and this chat: what she expects already teaches nothing more. It
fades, worked out at reading. It forbids nothing.
"""

from __future__ import annotations

import math
import time
from collections.abc import Iterable

from ...db import Database
from ..brainstem.tone import RESTED, Tone

_EVERYWHERE = 0
_ALL_RATE, _HERE_RATE = 0.07, 0.2
# A bad outcome teaches more than a good one.
_BAD = 1.5
_FADES = 60 * 86400
# Under this she does not notice how it draws her, from that it is strong.
_FAINT, _STRONG = 0.25, 0.6

_DEEDS = {
    "joined": "Joining in here unasked",
    "answered": "Answering here",
    "first": "Writing here first",
    "sticker": "Sending a sticker here",
    "photo": "Sending a picture here",
    "voice": "Sending a voice note here",
}


def learn(db: Database, act: str, chat_id: int, sign: int, strength: int) -> None:
    now = time.time()
    everywhere = _value(db, act, _EVERYWHERE, now)
    here = _value(db, act, chat_id, now)
    error = (sign - _bounded(everywhere + here)) * strength / 5
    error *= _BAD if sign < 0 else 1
    for chat, value in (
        (_EVERYWHERE, everywhere + _ALL_RATE * error),
        (chat_id, here + _HERE_RATE * error),
    ):
        db.write(
            "INSERT OR REPLACE INTO habits VALUES (?, ?, ?, ?)", act, chat, value, now
        )


def lean(db: Database, act: str, chat_id: int, tone: Tone = RESTED) -> float:
    """-1 to 1: how the deed draws her in this chat, seen through her mood."""
    now = time.time()
    found = _value(db, act, _EVERYWHERE, now) + _value(db, act, chat_id, now)
    found = _bounded(found)
    return _bounded(found * tone.tinted(1 if found > 0 else -1))


def words(act: str, pull: float) -> str:
    """What she feels of it; nothing when it hardly draws her either way."""
    if abs(pull) < _FAINT:
        return ""
    strong = abs(pull) >= _STRONG
    if pull > 0:
        how, went = "draws you strongly" if strong else "draws you", "well"
    else:
        how, went = "holds you back hard" if strong else "holds you back", "badly"
    return f"{_DEEDS[act]} {how}: it has gone {went}."


def block(db: Database, acts: Iterable[str], chat_id: int, tone: Tone) -> str:
    found = (words(act, lean(db, act, chat_id, tone)) for act in acts)
    lines = "\n".join(filter(None, found))
    return f"<draws_you>\n{lines}\n</draws_you>" if lines else ""


def _value(db: Database, act: str, chat_id: int, now: float) -> float:
    rows = db.rows(
        "SELECT value, at FROM habits WHERE act = ? AND chat_id = ?", act, chat_id
    )
    if not rows:
        return 0.0
    value, at = rows[0]
    return value * math.exp((at - now) / _FADES)


def _bounded(value: float) -> float:
    return max(-1.0, min(1.0, value))
