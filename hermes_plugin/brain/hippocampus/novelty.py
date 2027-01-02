"""What is new in what stirs her: the same thing again stirs only what it adds.

In a person the hippocampus holds what comes against what it has, and the difference is
what is felt and learned from. So one evening gone over in her head seven times is one
evening, and as the first trace fades, the thing can stir her again.
"""

from __future__ import annotations

import time

from ...db import Database
from ...spinal_cord.signal import Signal
from . import trace_store
from .stems import alike, stems
from .trace_store import Trace

# From so much in common it is the same thing in other words: what somebody stirs in
# her, and a thought of her own, which comes back in words less alike.
_SAME, _SAME_THOUGHT = 0.4, 0.3
# An outcome begins with these, whatever it is about.
_ANY = frozenset(stems("лучше хуже чуть ждал ожидал думал better worse expected than"))


def news(db: Database, kind: str, message: Signal, felt: tuple[str, int, int]) -> int:
    """How strongly it stirs beyond what is still on from that very thing; 0: not."""
    what, strength, sign = felt
    now = time.time()
    still = [
        trace.level(now)
        for trace in trace_store.alive(db, now)
        if (trace.kind, trace.chat_id, trace.user_id)
        == (kind, message.chat_id, message.sender_id)
        and trace.sign * sign >= 0
        and _same(trace, what, message)
    ]
    return max(0, round(strength - max(still, default=0.0)))


def _same(trace: Trace, what: str, message: Signal) -> bool:
    if message.chat_id:
        return alike(trace.what, what, _ANY) >= _SAME
    before, now = f"{trace.what} {trace.said}", f"{what} {message.text}"
    return alike(before, now, _ANY) >= _SAME_THOUGHT
