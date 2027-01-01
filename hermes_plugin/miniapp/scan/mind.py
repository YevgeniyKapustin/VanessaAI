"""What she holds in mind, thinks over, does and says."""

from __future__ import annotations

from ...brain.hippocampus.intentions import Held, Intentions
from ...brain.prefrontal.thought import read
from .base import DAY, Region, Row, Scan, clip, counts, lines, region

_KINDS = ("doing", "mean", "wait")
# There is no index by time in the sessions of Hermes: only the newest are looked at.
_NEWEST = 3000
_TOOLS = """
SELECT tool_name, COUNT(*), MAX(timestamp) FROM (
    SELECT tool_name, timestamp FROM messages
    WHERE id > (SELECT MAX(id) FROM messages) - ? AND role = 'tool')
WHERE tool_name IS NOT NULL AND timestamp > ? GROUP BY tool_name ORDER BY 2 DESC LIMIT 12
"""
_REASONED = """
SELECT timestamp, COALESCE(NULLIF(reasoning, ''), reasoning_content) FROM messages
WHERE role = 'assistant' AND COALESCE(NULLIF(reasoning, ''), reasoning_content, '') != ''
ORDER BY id DESC LIMIT 5
"""
_GESTURES = """
SELECT chat_id, text, reply_to_text, created_at FROM messages
WHERE role = 'reaction' AND sender_id IS NULL AND sender_name IS NULL
ORDER BY id DESC LIMIT 6
"""


def prefrontal(scan: Scan) -> Region:
    """Every intention is an item of its own; what she is at stands first."""
    held = Intentions(scan.db).everything(scan.now)
    return region(
        *(
            lines(kind, (_held(scan, one) for one in held if one.kind == kind))
            for kind in _KINDS
        )
    )


def _held(scan: Scan, one: Held) -> Row:
    return {
        "text": one.what,
        "at": one.at,
        "moment": one.moment,
        "number": one.number,
        **scan.place(one.chat_id),
    }


def cortex(scan: Scan) -> Region:
    found = scan.turns.rows(_REASONED)
    return region(
        lines("reasoned", ({"at": at, "text": clip(text)} for at, text in found))
    )


def motor(scan: Scan) -> Region:
    tools = scan.turns.rows(_TOOLS, _NEWEST, scan.now - DAY)
    done = lines(
        "gestures",
        (
            {"text": emoji, "about": clip(to, 200), "at": at, **scan.place(chat)}
            for chat, emoji, to, at in scan.db.rows(_GESTURES)
        ),
    )
    last = max((at for *_, at in tools), default=0.0)
    used = counts("tools", {name: count for name, count, _ in tools})
    return region(used, done, at=max(last, region(done)["at"]))


def broca(scan: Scan) -> Region:
    """What she wanted to say beside the words her voice found for it."""
    said = scan.db.rows(
        "SELECT kept, whole, sent_at FROM answers ORDER BY id DESC LIMIT 6"
    )
    return region(
        lines("said", (_said(*row) for row in said)),
        lines(
            "unsaid",
            (
                {"text": clip(text), "at": at, **scan.place(chat)}
                for chat, text, at in scan.db.rows(
                    "SELECT chat_id, text, created_at FROM unsaid ORDER BY id DESC"
                )
            ),
        ),
    )


def _said(kept: str, whole: str, at: float) -> Row:
    thought = read(whole)
    point = "" if thought.bare else clip(thought.point)
    return {"text": clip(kept), "point": point, "at": at}
