"""One thing that may come to her mind when nobody asks anything of her."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Piece:
    weight: float
    text: str
    # Of an intention whose moment has come.
    number: int = 0
    # Of messages she has not read there.
    chat: int = 0
    # The chat of what she means to do there.
    at: int = 0
