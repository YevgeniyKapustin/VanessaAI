"""How what she holds weakens with time.

One curve for what is kept, `held`, and the shorter one of a feeling that is on now.
A stronger one lasts longer on both.
"""

from __future__ import annotations

import math

# In this many hours times its strength a live feeling falls about threefold.
_HOURS = 1.5
# Unused for this many days times its strength, a memory is held half as well.
_DAYS = 9
# Below this nothing of a live feeling is left.
ALIVE = 0.5

_HOUR, _DAY = 3600, 86400


def level(strength: float, age: float) -> float:
    """How strong a feeling still is, ``age`` seconds after it stirred."""
    return strength * math.exp(-max(0.0, age) / _HOUR / (_HOURS * strength))


def held(age: float, strength: float) -> float:
    """From 1 to 0: how well she holds what last came to mind ``age`` seconds ago."""
    return 1 / (1 + max(0.0, age) / _DAY / (_DAYS * strength))


def age_of(part: float, strength: float) -> float:
    """After how many seconds only this part of it is held."""
    return _DAY * _DAYS * strength * (1 / part - 1)
