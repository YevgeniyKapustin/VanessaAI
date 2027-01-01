"""In sleep the day's strongest moments play back by themselves."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import tzinfo
from itertools import groupby

from ...db import Database
from ..temporal.elsewhere import opening
from ..temporal.lines import line
from . import trace_store
from .journal import Journal
from .rows import COLUMNS, to_context

# So many moments, of each the message and two on either side.
_MOMENTS, _AROUND = 5, 2
_LINE, _ROOM = 250, 8000

type Rows = dict[int, tuple]


def replayed(db: Database, journal: Journal, since: float, zone: tzinfo) -> str:
    """The talk around what stirred her most since ``since``, in order of time."""
    titles = journal.groups()
    picked: Rows = {}
    text = ""
    for around in _strongest(db, since):
        more = _shown(picked | around, titles, zone)
        if len(more) <= _ROOM:
            picked, text = picked | around, more
    return text


def _strongest(db: Database, since: float) -> list[Rows]:
    """The talks around the strongest moments, the strongest first."""
    found = trace_store.select(db, "at > ? ORDER BY strength DESC, at DESC", since)
    moments: list[Rows] = []
    seen: set[int] = set()
    for around in (_around(db, trace) for trace in found):
        # A moment with nothing new of it is the same one again.
        if around.keys() <= seen:
            continue
        moments.append(around)
        seen |= around.keys()
        if len(moments) == _MOMENTS:
            break
    return moments


def _around(db: Database, trace: trace_store.Trace) -> Rows:
    """The rows of the talk around the message a trace came from, by row id."""
    own = db.rows(
        "SELECT id FROM messages WHERE chat_id = ? AND sender_id = ? "
        "AND role = 'user' AND created_at <= ? "
        "ORDER BY substr(text, 1, 250) = ? DESC, id DESC LIMIT 1",
        trace.chat_id,
        trace.user_id,
        min(trace.at, time.time()),
        trace.said,
    )
    if not own:
        return {}
    side = (
        f"SELECT * FROM (SELECT id, chat_id, {COLUMNS} FROM messages "  # noqa: S608 - constants only
        "WHERE chat_id = ?1 AND role IN ('user', 'assistant') AND id "
    )
    rows = db.rows(
        f"{side}<= ?2 ORDER BY id DESC LIMIT ?3) "
        f"UNION ALL {side}> ?2 ORDER BY id LIMIT ?4)",
        trace.chat_id,
        own[0][0],
        _AROUND + 1,
        _AROUND,
    )
    return {row[0]: row[1:] for row in rows}


def _shown(rows: Rows, titles: dict[int, str], zone: tzinfo) -> str:
    """Row ids grow with time; the chat is named where it changes."""
    ordered = [rows[row_id] for row_id in sorted(rows)]
    blocks = [
        _talk(chat_id, [row[1:] for row in part], titles, zone)
        for chat_id, part in groupby(ordered, key=lambda row: row[0])
    ]
    if not blocks:
        return ""
    return "\n".join(("<moments_today>", *blocks, "</moments_today>"))


def _talk(chat_id: int, rows: list[tuple], titles: dict[int, str], zone: tzinfo) -> str:
    talk = [to_context(row) for row in rows]
    talk = [
        replace(item, content=item.content[:_LINE], reply_to_text=None) for item in talk
    ]
    lines = (line(item, zone) for item in talk)
    return "\n".join((opening(chat_id, titles, talk), *lines, "</chat>"))
