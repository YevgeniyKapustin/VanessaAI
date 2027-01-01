"""What touched her comes to her wandering mind, the stronger the more often."""

from __future__ import annotations

import random
from datetime import datetime, tzinfo
from html import escape

from ...db import Database
from ..brainstem.tone import Tone
from ..hippocampus import reactions, trace_store
from ..hippocampus.traces import place
from .piece import Piece

# The pull of a feeling of level 3; others pull by their level.
_STIRRED, _STRONG = 2.0, 3
# One that is over comes up so much more rarely than the same one would live.
_OVER = 0.3
_LENGTH = 100


def stirred(db: Database, zone: tzinfo, now: float, tone: Tone) -> Piece | None:
    """One feeling that is still on, or a strong old one that comes back."""
    found = [
        (t.level(now) * tone.tinted(t.sign), t, "it still stirs in you")
        for t in trace_store.alive(db, now)
    ]
    for trace in trace_store.select(db, "strength > 1"):
        if trace_store.can_come_back(trace, now):
            day = f"{datetime.fromtimestamp(trace.at, zone):%d.%m}"
            opening = f"it comes back to you from {day}"
            weight = _OVER * trace.back(now) * tone.tinted(trace.sign)
            found.append((weight, trace, opening))
    if not found:
        return None
    weights = [weight for weight, _, _ in found]
    weight, trace, opening = random.choices(found, weights)[0]  # noqa: S311
    slip = trace.kind == trace_store.SLIPPED
    who = f"your slip{place(trace.chat_id)}" if slip else trace.name
    text = escape(f"{opening}, {who}: {trace.what}", quote=False)
    return Piece(_STIRRED * weight / _STRONG, text)


def reacted(db: Database, now: float, tone: Tone) -> Piece | None:
    """A fresh reaction to her words."""
    found = reactions.alive(db, now)
    if not found:
        return None
    levels = [one.level(now) * tone.tinted(one.sign) for one in found]
    number = random.choices(range(len(found)), levels)[0]  # noqa: S311
    one = found[number]
    who = ", ".join(f"{name} {emoji}" for name, emoji in one.who)
    text = f"{who} on your words «{' '.join(one.text.split())[:_LENGTH]}»"
    return Piece(_STIRRED * levels[number] / _STRONG, escape(text, quote=False))
