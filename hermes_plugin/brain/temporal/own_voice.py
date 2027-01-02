"""Her own voice, known as hers: what comes back to her ears is not somebody's words.

The brain keeps a copy of what it has the mouth say and takes it away from what the
ears bring. Without it she would answer herself wherever the other has no headphones.
"""

from __future__ import annotations

import math
import time
from collections import deque

from ..hippocampus.stems import words

# The copy is kept so long after the words were begun.
_KEPT = 45.0
# So much of what she hears are words she has just said: it is her own voice.
_HERS = 0.7
# A word or two anybody may say after her, but not while she says them herself: what she
# has said is so long on its way to the other and back.
_LEAST, _BACK = 3, 2.0


class OwnVoice:
    def __init__(self) -> None:
        self._said: deque[tuple[float, list[str]]] = deque(maxlen=8)
        # What she has said without a pause, and when she fell silent; inf: she speaks.
        self._now: list[list[str]] = []
        self._over = -math.inf

    def says(self, text: str) -> None:
        said = words(text)
        self._now = [*self._now, said] if self.sounds else [said]
        self._said.append((time.time(), said))
        self._over = math.inf

    def over(self) -> None:
        self._over = time.time()

    @property
    def sounds(self) -> bool:
        """What comes to her ears now may be her own."""
        return time.time() < self._over + _BACK

    def hears(self, text: str, *, over_hers: bool) -> bool:
        """It is herself she hears. ``over_hers``: it began while she could hear herself."""
        heard, since = words(text), time.time() - _KEPT
        if len(heard) < _LEAST:
            return over_hers and any(_runs(heard, said) for said in self._now)
        hers = {word for at, said in self._said if at > since for word in said}
        return sum(word in hers for word in heard) >= _HERS * len(heard)


def _runs(heard: list[str], said: list[str]) -> bool:
    """One word after another, as she has said them."""
    return bool(heard) and f" {' '.join(heard)} " in f" {' '.join(said)} "
