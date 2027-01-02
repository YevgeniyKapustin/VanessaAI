"""Directions from her own body and how long ago, in words."""

from __future__ import annotations

_MINUTE, _HOUR = 60, 3600
# Up to so many seconds it is "a moment ago", and up to so many they are counted.
_JUST, _SECONDS = 5, 90
# Up to so many degrees aside.
_BEFORE, _HALF, _BESIDE, _BEHIND = 25.0, 65.0, 115.0, 155.0


def side(degrees: float) -> str:
    """``degrees``: to her right, below zero to her left."""
    degrees = (degrees + 180.0) % 360.0 - 180.0
    far, hand = abs(degrees), "right" if degrees > 0 else "left"
    if far <= _BEFORE:
        return "right before you"
    if far <= _HALF:
        return f"before you, to the {hand}"
    if far <= _BESIDE:
        return f"to your {hand}"
    return f"behind you, to the {hand}" if far <= _BEHIND else "behind you"


def ago(seconds: float) -> str:
    if seconds < _JUST:
        return "a moment ago"
    if seconds < _SECONDS:
        return f"{seconds:.0f} seconds ago"
    if seconds < _SECONDS * _MINUTE:
        return f"{seconds / _MINUTE:.0f} minutes ago"
    return f"{seconds / _HOUR:.0f} hours ago"
