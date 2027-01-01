"""A moment that touched her comes back by itself, long after the talk is gone.

A trace keeps the words it came from, so it is found by her own words for what a
message reminds her of, as an old day is.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from datetime import datetime, tzinfo
from html import escape

from ...core.messages import ContextMessage
from ...db import Database
from ...spinal_cord.signal import Signal
from ..brainstem.tone import Tone
from . import trace_store
from .cues import Cues, scores
from .traces import place

# Moments that come back at once: rested, and hardly awake.
_BACK = (2, 1)
_ABOUT = {
    trace_store.FELT: "you felt",
    trace_store.CAME_OUT: "it came out",
    trace_store.SLIPPED: "you slipped",
}

type Moment = list[trace_store.Trace]


def moments(
    db: Database,
    wanted: Cues,
    messages: Sequence[Signal],
    log: Sequence[ContextMessage],
    zone: tzinfo,
    tone: Tone,
) -> list[str]:
    """Lines of the moments that answer to the cues, but those before her eyes."""
    found = _unseen(db, messages, log)
    texts = [
        " ".join((part[0].name, part[0].said, *(trace.what for trace in part)))
        for part in found
    ]
    weighed = [
        score * tone.tinted(_sign(part))
        for score, part in zip(scores(wanted, texts), found, strict=True)
    ]
    ranked = sorted(range(len(found)), key=lambda number: -weighed[number])
    back = [number for number in ranked if weighed[number] > 0][: tone.room(*_BACK)]
    return [_line(found[number], zone) for number in back]


def _sign(part: Moment) -> int:
    return max(part, key=lambda trace: (trace.strength, trace.sign != 0)).sign


def _unseen(
    db: Database, messages: Sequence[Signal], log: Sequence[ContextMessage]
) -> list[Moment]:
    here, now = messages[-1].chat_id, time.time()
    only = trace_store.only_chat(here)
    persons = {item.sender_id for item in messages}
    shown = {
        trace.id
        for kind in (trace_store.FELT, trace_store.CAME_OUT)
        for part in trace_store.before_eyes(db, kind, here, persons, now)
        for trace in part
    }
    # A live slip of this chat has a block of its own.
    shown |= {
        trace.id
        for trace in trace_store.alive(db, now)
        if (trace.kind, trace.chat_id) == (trace_store.SLIPPED, here)
    }
    asked = {(here, item.sender_id, item.text[:250]) for item in messages}
    # The talk she is in is no memory yet.
    asked |= {(here, item.sender_id, item.content[:250]) for item in log}
    parts: dict[tuple, Moment] = {}
    for trace in trace_store.select(db, "? IS NULL OR chat_id = ?1", only):
        words = (trace.chat_id, trace.user_id, trace.said)
        # Both traces of one message are one moment.
        parts.setdefault((*words, int(trace.at // 60)), []).append(trace)
    return [
        part
        for key, part in reversed(parts.items())
        if key[:3] not in asked and shown.isdisjoint(trace.id for trace in part)
    ]


def _line(part: Moment, zone: tzinfo) -> str:
    first = part[0]
    day = f"{datetime.fromtimestamp(first.at, zone):%d.%m}"
    said = " ".join(first.said.split())
    # Of her own it is the thought it came with.
    how = "said" if first.chat_id else "thinking"
    words = f" {how} «{said}»;" if said else ""
    felt = "; ".join(f"{_ABOUT[trace.kind]}: {trace.what}" for trace in part)
    text = escape(f"{first.name}{place(first.chat_id)}{words} {felt}", quote=False)
    return f"- {day}, {text}"
