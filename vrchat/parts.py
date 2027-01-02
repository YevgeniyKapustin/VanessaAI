"""What the parts of her avatar are called, in words: its author writes short names."""

from __future__ import annotations

import re

# Of the avatar she wears now, as its author has them.
_SHORT = {
    "Chem": "shirt",
    "Short": "shorts",
    "Stocking": "stockings",
    "TighHigh": "thigh highs",
    "VestLarge": "jacket",
}
_NEXT_WORD = re.compile(r"(?<=[a-z])(?=[A-Z])|_+")


def in_words(name: str) -> str:
    return _SHORT.get(name) or " ".join(_NEXT_WORD.sub(" ", name).split()).lower()
