"""What a memory is looked for by, and which texts answer to it best.

A cue is a word stem with a weight: her own words for what a message brings back
to her weigh more than the words of the message. A rare word tells more than a
common one.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence

from ...spinal_cord.signal import Signal
from .stems import stems

type Cues = dict[str, float]

_HERS = 2.0
# A word of a message in more texts than this and than a quarter of all says
# nothing. Her own words she chose, so they always count.
_COMMON_IN = 10
# What stands for a photo or a file is no word of anybody.
_PLACEHOLDER = re.compile(r"\[[^\]]*\]")


def said(messages: Sequence[Signal]) -> str:
    """The words of the messages and of what they quote."""
    parts = [f"{item.text} {item.reply_to_text or ''}" for item in messages]
    return _PLACEHOLDER.sub(" ", " ".join(parts))


def cues(text: str, hers: str = "") -> Cues:
    return dict.fromkeys(stems(text), 1.0) | dict.fromkeys(stems(hers), _HERS)


def best(wanted: Cues, texts: Sequence[str]) -> list[int]:
    """Numbers of the texts that answer to the cues, the best first; ties as given."""
    found = scores(wanted, texts)
    ranked = sorted(range(len(texts)), key=lambda number: -found[number])
    return [number for number in ranked if found[number] > 0]


def scores(wanted: Cues, texts: Sequence[str]) -> list[float]:
    """How well each text answers to the cues."""
    found = [stems(text) & wanted.keys() for text in texts]
    seen = Counter(word for hits in found for word in hits)
    most = max(_COMMON_IN, len(texts) / 4)
    weights = {
        word: wanted[word] * math.log(1 + len(texts) / count)
        for word, count in seen.items()
        if count <= most or wanted[word] == _HERS
    }
    return [sum(weights.get(word, 0.0) for word in hits) for hits in found]
