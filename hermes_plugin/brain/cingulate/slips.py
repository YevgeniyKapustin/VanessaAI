"""Her own slips: what she got wrong in her words, as she sees it after.

She notices one with the first short step on a message and sees it until she has
spoken there again. What she does about it is hers.
"""

from __future__ import annotations

import time
from datetime import datetime, tzinfo
from html import escape

from ...core.side_lines import split_felt, take_line
from ...db import Database
from ...spinal_cord.signal import Signal
from ..hippocampus import trace_store
from ..hippocampus.fading import ALIVE
from ..hippocampus.traces import block, place, strength_word

_WORD = "SLIPPED"
# A line with the number at its end, and of it what she keeps.
_LINE, _WHAT = 300, 120
_OF_DAY = 10
# The line of her quick look goes out at once with the slip and is no answer to it.
_REFLEX = 5


def take(db: Database, message: Signal, answer: str) -> tuple[str, str]:
    """Keeps the slip the first step names; the answer without that line."""
    rest, said = take_line(answer, _WORD, _LINE)
    what, strength, _ = split_felt(said)
    what = what[:_WHAT]
    if what and message.chat_id and _new(db, message.chat_id, what):
        felt = (what, strength, -1)
        trace_store.leave(db, trace_store.SLIPPED, message, felt)
    return rest, what


def shown(db: Database, chat_id: int, zone: tzinfo) -> str:
    """For a talk in this chat: a live one she has not spoken after."""
    now = time.time()
    trace = _unanswered(db, chat_id)
    if trace is None or trace.level(now) < ALIVE:
        return ""
    moment = f"{datetime.fromtimestamp(trace.at, zone):%H:%M}"
    how = strength_word(trace.level(now))
    line = f"- {moment}{how}: {escape(trace.what, quote=False)}"
    return block("you_slipped", "What you got wrong in your own words here.", line)


def of_day(db: Database, since: float, zone: tzinfo) -> str:
    """Those since she last slept, for the night."""
    found = trace_store.select(
        db,
        "kind = ? AND at > ? ORDER BY id DESC LIMIT ?",
        trace_store.SLIPPED,
        since,
        _OF_DAY,
    )
    lines = "\n".join(
        f"- {datetime.fromtimestamp(trace.at, zone):%H:%M}{place(trace.chat_id)}: "
        f"{escape(trace.what, quote=False)}"
        for trace in reversed(found)
    )
    return block("slipped_today", "", lines)


def _new(db: Database, chat_id: int, what: str) -> bool:
    """Not while the last one there is of her same message, nor the same words."""
    if _unanswered(db, chat_id) is not None:
        return False
    return all(_plain(trace.what) != _plain(what) for trace in _kept(db, chat_id))


def _unanswered(db: Database, chat_id: int) -> trace_store.Trace | None:
    kept = _kept(db, chat_id)
    if not kept:
        return None
    spoke = db.rows(
        "SELECT 1 FROM messages WHERE role = 'assistant' AND created_at > ? "
        "AND chat_id = ? LIMIT 1",
        kept[-1].at + _REFLEX,
        chat_id,
    )
    return None if spoke else kept[-1]


def _kept(db: Database, chat_id: int) -> list[trace_store.Trace]:
    where = "kind = ? AND chat_id = ? ORDER BY id"
    return trace_store.select(db, where, trace_store.SLIPPED, chat_id)


def _plain(what: str) -> str:
    return " ".join(what.casefold().split()).strip(".!… ")
