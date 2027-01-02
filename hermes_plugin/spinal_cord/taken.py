"""What became of a signal her brain has taken in."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Taken:
    """With ``reply`` her turn begins, or the one that runs takes it up."""

    reply: bool
    reason: str
    # A line she has already said to it.
    said: str | None = None
    # Files of older pictures she has not seen yet.
    pictures: tuple[str, ...] = ()
    # The same in words, in the middle of her work.
    shown: str = ""
