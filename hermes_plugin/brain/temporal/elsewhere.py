"""What goes on in her other chats: she is one person in all of them.

How much of a chat she keeps in mind is what it means to her now: how fresh it is,
what stirred there, whether the one who writes was there, what she wants there.
"""

from __future__ import annotations

import math
import time
from datetime import tzinfo
from html import escape

from ...db import Database
from ...spinal_cord.signal import is_group
from ..brainstem.tone import Tone
from ..hippocampus import reactions, trace_store
from ..hippocampus.intentions import Intentions
from ..hippocampus.journal import Journal
from .lines import line

# The freshness of a chat falls about threefold in so many hours.
_FRESH = 3 * 3600
# One level of a live feeling there, the writer having been there, something to do.
_FEELING, _WRITER, _MEANT = 0.3, 0.5, 0.3
# The writer counts as having talked there for so long.
_TALKED = 86400
# A chat silent for longer comes only by a live feeling.
_SILENT = 3 * 86400
# Lines of one chat at a weight of one and the fewest worth showing.
_PER_CHAT, _LEAST = 12, 2
# Lines of all her other chats: rested, and hardly awake.
_ALL = (40, 12)

_ABOUT = """You are one and the same person in every chat. This is what went on
lately in your other chats. A private chat is between you and that person: what
is said there is normally expected to stay there, the way a friend keeps what
was told to them alone. A group is seen by everybody in it."""


def recent_talks(
    db: Database, journal: Journal, chat_id: int, writer: int, tone: Tone
) -> list[tuple[int, list]]:
    """The other chats that matter now, the weightiest first, and their last lines.

    ``writer``: who writes to her in ``chat_id``; 0: nobody.
    """
    talks, room = [], tone.room(*_ALL)
    for weight, other in _weighed(db, chat_id, writer, time.time()):
        count = min(round(_PER_CHAT * min(1.0, weight)), room)
        if count < _LEAST:
            continue
        talk = journal.log(other, count)
        room -= len(talk)
        talks.append((other, talk))
    return talks


def _weighed(
    db: Database, chat_id: int, writer: int, now: float
) -> list[tuple[float, int]]:
    last = db.rows(
        "SELECT chat_id, MAX(created_at) FROM messages WHERE chat_id != ? "
        "AND role IN ('user', 'assistant') GROUP BY chat_id",
        chat_id,
    )
    felt = _felt(db, now)
    there = _talked(db, writer, now)
    meant = {
        held.chat_id for held in Intentions(db).everything(now) if held.kind != "doing"
    }
    found = [
        (
            math.exp(-(now - at) / _FRESH)
            + _FEELING * felt.get(other, 0.0)
            + _WRITER * (other in there)
            + _MEANT * (other in meant),
            other,
        )
        for other, at in last
        if now - at <= _SILENT or other in felt
    ]
    return sorted(found, reverse=True)


def _felt(db: Database, now: float) -> dict[int, float]:
    """The level of the strongest live feeling or outcome of each chat."""
    levels = [(t.chat_id, t.level(now)) for t in trace_store.alive(db, now)]
    levels += [(one.chat_id, one.level(now)) for one in reactions.alive(db, now)]
    # Of a chat the last one stays, the strongest.
    return dict(sorted(levels, key=lambda one: one[1]))


def _talked(db: Database, writer: int, now: float) -> set[int]:
    if not writer:
        return set()
    rows = db.rows(
        "SELECT DISTINCT chat_id FROM messages WHERE sender_id = ? "
        "AND role = 'user' AND created_at >= ?",
        writer,
        now - _TALKED,
    )
    return {row[0] for row in rows}


def elsewhere(
    db: Database,
    journal: Journal,
    chat_id: int,
    writer: int,
    zone: tzinfo,
    tone: Tone,
) -> str:
    titles = journal.groups()
    blocks = []
    for other, talk in recent_talks(db, journal, chat_id, writer, tone):
        lines = "\n".join(line(item, zone) for item in talk)
        blocks.append(f"{opening(other, titles, talk)}\n{lines}\n</chat>")
    if not blocks:
        return ""
    return "<other_chats>\n{}\n{}\n</other_chats>".format(_ABOUT, "\n".join(blocks))


def opening(chat_id: int, titles: dict[int, str], talk: list) -> str:
    """Where a talk was: a group everybody sees, or a private chat."""
    if is_group(chat_id):
        title = escape(titles.get(chat_id) or "untitled")
        return f'<chat type="group" title="{title}">'
    names = [item.sender_name for item in talk if item.role == "user"]
    name = escape(names[-1] if names else "?")
    return f'<chat type="private" with="{name}">'
