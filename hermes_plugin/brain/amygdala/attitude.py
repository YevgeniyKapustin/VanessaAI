"""What she feels for each person: good and bad stick to those they came with.

The first impression weighs most, a bad thing more than a good one, and it fades
slowly. What she brought with her is not laid on them: her mood, her being spent, a slip
of her own. Two accounts of one person are one person. It gives no rights and takes none.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from ...db import Database
from ..brainstem.tone import Tone

# Each time teaches so much less than the first, down to so little.
_FIRST_RATE, _LEAST_RATE = 0.5, 0.1
_BAD = 1.5
_FADES = 180 * 86400
# From this she likes somebody or is wary of them, from that it is strong.
LIKES, _STRONG = 0.25, 0.65


@dataclass(frozen=True, slots=True)
class Before:
    """How she was before a feeling came."""

    tone: Tone
    # She got something wrong herself there.
    slipped: bool = False

    def theirs(self, sign: int) -> float:
        """From 0 to 1: how much of it comes from the other one."""
        if sign < 0 and self.slipped:
            return 0.0
        awake = self.tone.alertness if sign < 0 else 1.0
        return awake * (1 - max(0.0, sign * self.tone.mood))


def felt(db: Database, user_id: int, sign: int, strength: float) -> None:
    """Something with a sign about this person; somebody unmet leaves nothing."""
    rows = db.rows(
        "SELECT warmth, warmed, felt, CASE same_as WHEN 0 THEN user_id ELSE same_as END "
        "FROM people WHERE user_id = ?",
        user_id,
    )
    if not sign or not strength or not rows:
        return
    warmth, warmed, times, person = rows[0]
    warmth = held(warmth, warmed)
    rate = max(_LEAST_RATE, _FIRST_RATE / (times + 1)) * strength / 5
    warmth += rate * (_BAD if sign < 0 else 1) * (sign - warmth)
    db.write(
        "UPDATE people SET warmth = ?, warmed = ?, felt = ? "
        "WHERE user_id = ? OR same_as = ?",
        max(-1.0, min(1.0, warmth)),
        time.time(),
        times + 1,
        person,
        person,
    )


def held(warmth: float, warmed: float) -> float:
    """What is left of it now."""
    return warmth * math.exp((warmed - time.time()) / _FADES) if warmth else 0.0


def of(db: Database, user_id: int) -> float:
    rows = db.rows("SELECT warmth, warmed FROM people WHERE user_id = ?", user_id)
    return held(*rows[0]) if rows else 0.0


def words(warmth: float) -> str:
    if abs(warmth) < LIKES:
        return ""
    if warmth > 0:
        return "you are fond of them" if warmth >= _STRONG else "you like them"
    return "you cannot stand them" if -warmth >= _STRONG else "you are wary of them"
