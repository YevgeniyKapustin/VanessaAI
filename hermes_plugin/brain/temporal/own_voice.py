"""Her own voice, known as hers: what comes back to her ears is not somebody's words.

The brain keeps a copy of what it has the mouth say and takes it away from what the
ears bring. Without it she would answer herself wherever the other has no headphones.
"""

from __future__ import annotations

import time
from collections import deque

from ..hippocampus.stems import words

# The copy is kept so long after the words were begun.
_KEPT = 45.0
# So much of what she hears are words she has just said: it is her own voice.
_HERS = 0.7
# A word or two anybody may say after her.
_LEAST = 3


class OwnVoice:
    def __init__(self) -> None:
        self._said: deque[tuple[float, frozenset[str]]] = deque(maxlen=8)

    def says(self, text: str) -> None:
        self._said.append((time.time(), frozenset(words(text))))

    def hears(self, text: str) -> bool:
        """It is herself she hears."""
        heard, since = words(text), time.time() - _KEPT
        hers = frozenset().union(*(said for at, said in self._said if at > since))
        if len(heard) < _LEAST:
            return False
        return sum(word in hers for word in heard) >= _HERS * len(heard)
