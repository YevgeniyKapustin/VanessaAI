"""Silence beside somebody presses within seconds, where being alone takes hours.

Each time nobody takes up what came to her she bears it longer, and a word of theirs
makes it press as at first. No model is asked for it.
"""

from __future__ import annotations

import math
import random

# A silence of about so many seconds makes a person say something.
_TAU = 12.0
# Nobody took it up: she bears so many times as much, up to so much in all.
_BEARS, _MOST = 2.2, 900.0


def presses(quiet: float, unanswered: int, alertness: float, beat: float) -> bool:
    """``quiet``: seconds nobody has spoken; ``beat``: the seconds this chance is for."""
    tau = min(_MOST, _TAU * _BEARS**unanswered)
    hazard = 2 * quiet / tau**2
    return random.random() < alertness * (1 - math.exp(-hazard * beat))  # noqa: S311
