"""Her mood: what the last days left, against what she is used to.

Nothing is stored: it is a leaky sum of the traces and the reactions to her words.
Five small hurts in a row weigh more than one blow, a usual chatty day is no mood
at all, and silence after good weeks gets her down.
"""

from __future__ import annotations

import math

from ...db import Database
from ..hippocampus import reactions, trace_store

# A thing weighs on her mood about threefold less after so many seconds.
_FADES = 12 * 3600
# So much of what she is used to is taken off what was lately.
_USED = 0.7
# Less than this in all does not move her far.
_LEAST_SWING = 8.0
# Spent, she takes a bad thing worse by up to this part.
_WORSE = 0.5
# Both traces of one message are left within so many seconds.
_AT_ONCE = 60

# When, how strongly and how pleasant.
type _Felt = tuple[float, int, int]


def mood(db: Database, now: float, alertness: float) -> float:
    """From -1, very low, to 1, very good."""
    since = now - trace_store.MOOD_SPAN
    found = [*_moments(db, since)]
    found += [(one.at, one.strength, one.sign) for one in reactions.answers(db, since)]
    worse = 1 + _WORSE * (1 - alertness)
    felt = [
        (at, sign * strength * (worse if sign < 0 else 1))
        for at, strength, sign in found
        if at <= now
    ]
    lately = sum(value * math.exp((at - now) / _FADES) for at, value in felt)
    # A steady life leaves this much of each sum in the leaky one.
    share = _FADES / trace_store.MOOD_SPAN
    usual = _USED * share * sum(value for _, value in felt)
    swing = max(_LEAST_SWING, share * sum(abs(value) for _, value in felt))
    return math.tanh((lately - usual) / swing)


def _moments(db: Database, since: float) -> list[_Felt]:
    """What she felt and how it came out, once for one message: the stronger."""
    found: list[_Felt] = []
    last: dict[tuple[int, int, str], int] = {}
    for trace in trace_store.select(db, "at > ? ORDER BY at", since):
        words = (trace.chat_id, trace.user_id, trace.said)
        one = (trace.at, trace.strength, trace.sign)
        number = last.get(words)
        if number is None or trace.at - found[number][0] > _AT_ONCE:
            last[words] = len(found)
            found.append(one)
        elif (one[1], one[2] != 0) > (found[number][1], found[number][2] != 0):
            found[number] = one
    return found
