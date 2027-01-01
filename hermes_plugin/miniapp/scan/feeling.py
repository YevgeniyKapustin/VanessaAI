"""What stirs in her, what came out, what she is used to and where thoughts go."""

from __future__ import annotations

from ...brain.amygdala import attitude
from ...brain.basal_ganglia import habits
from ...brain.brainstem.tone import Tone
from ...brain.cingulate.missed import away
from ...brain.hippocampus import reactions, trace_store
from ...brain.hippocampus.fading import ALIVE
from ...brain.hippocampus.trace_store import CAME_OUT, FELT, SLIPPED, Trace
from .base import DAY, Block, Region, Row, Scan, bars, clip, counts, lines, region
from .body import state

_LAST = 8
# A reaction older than this is no news.
_REACTED = 3 * DAY
_VERDICTS = """
SELECT reason, COUNT(*) FROM messages
WHERE role = 'user' AND reason LIKE 'look%' AND created_at > ? GROUP BY reason
"""
_LATELY = """
SELECT chat_id, sender_name, text, created_at, reason FROM messages
WHERE role = 'user' AND reason LIKE 'look%' ORDER BY id DESC LIMIT ?
"""
_HOPED = """
SELECT i.chat_id, i.expected, i.came, i.sent_at, COALESCE(m.text, '') FROM initiatives i
LEFT JOIN messages m ON m.chat_id = i.chat_id AND m.message_id = i.message_id
     AND m.role = 'assistant'
WHERE i.expected != '' ORDER BY i.id DESC LIMIT 5
"""
_THOUGHTS = "SELECT at, what, pull, came FROM thoughts ORDER BY id DESC LIMIT ?"


def amygdala(scan: Scan) -> Region:
    on = [one for one in trace_store.alive(scan.db, scan.now) if one.kind == FELT]
    on.sort(key=lambda one: -one.level(scan.now))
    warm = scan.db.rows("SELECT name, warmth, warmed FROM people WHERE warmth != 0")
    held = [(name, attitude.held(warmth, warmed)) for name, warmth, warmed in warm]
    return region(
        lines("feels", (_trace(scan, one) for one in on)),
        lines("felt", (_trace(scan, one) for one in _past(scan, FELT))),
        bars("attitude", sorted(held, key=lambda one: -abs(one[1]))),
    )


def reward(scan: Scan) -> Region:
    return region(
        lines("came_out", (_trace(scan, one) for one in _last(scan, CAME_OUT))),
        lines(
            "hoped",
            (
                {"text": hoped, "came": came, "about": clip(said, 200), "at": at}
                | scan.place(chat)
                for chat, hoped, came, at, said in scan.db.rows(_HOPED)
            ),
        ),
        _reactions(scan),
    )


def cingulate(scan: Scan) -> Region:
    missed = sorted(away(scan.db, scan.now), reverse=True)[:5]
    return region(
        lines(
            "thoughts",
            (
                {"at": at, "text": what, "pull": pull, "came": came}
                for at, what, pull, came in scan.db.rows(_THOUGHTS, _LAST)
            ),
        ),
        lines("slips", (_trace(scan, one) for one in _last(scan, SLIPPED))),
        bars("missed", ((name, weight / 3) for weight, name, _ in missed)),
    )


def basal(scan: Scan) -> Region:
    return region(
        counts("verdicts", dict(scan.db.rows(_VERDICTS, scan.now - DAY))),
        _habits(scan),
        lines(
            "decided",
            (
                {"text": clip(text, 200), "who": who, "at": at, "verdict": reason}
                | scan.place(chat)
                for chat, who, text, at, reason in scan.db.rows(_LATELY, _LAST)
            ),
        ),
    )


def _habits(scan: Scan) -> Block | None:
    """How each deed draws her where she has tried it, seen through her mood."""
    now = state(scan)
    tone = Tone(now.get("alertness", 1.0), now.get("mood", 0.0))
    known = scan.db.rows("SELECT act, chat_id FROM habits WHERE chat_id != 0")
    found = [
        {"act": act, "value": round(habits.lean(scan.db, act, chat, tone), 3)}
        | scan.place(chat)
        for act, chat in known
    ]
    found.sort(key=lambda one: -abs(one["value"]))
    return {"key": "habits", "bars": found} if found else None


def _reactions(scan: Scan) -> Block | None:
    found = reactions.answers(scan.db, scan.now - _REACTED)
    return lines(
        "reactions",
        (
            {
                "text": " ".join(emoji for _, emoji in one.who),
                "who": ", ".join(dict.fromkeys(name for name, _ in one.who)),
                "about": clip(one.text, 200),
                "at": one.at,
                **scan.place(one.chat_id),
            }
            for one in reversed(found[-_LAST:])
        ),
    )


def _last(scan: Scan, kind: str) -> list[Trace]:
    return trace_store.select(scan.db, "kind = ? ORDER BY id DESC LIMIT ?", kind, _LAST)


def _past(scan: Scan, kind: str) -> list[Trace]:
    return [one for one in _last(scan, kind) if one.level(scan.now) < ALIVE]


def _trace(scan: Scan, one: Trace) -> Row:
    return {
        "text": one.what,
        "who": one.name if one.user_id else "",
        "about": clip(one.said, 200),
        "at": one.at,
        "strength": one.strength,
        "left": round(one.level(scan.now), 2),
        "sign": one.sign,
        **scan.place(one.chat_id),
    }
