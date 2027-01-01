"""What keeps her going: sleep, tone, attention and the way in and out."""

from __future__ import annotations

from typing import Any

from ...brain.amygdala.mood import mood
from ...brain.hypothalamus import boredom
from .base import DAY, Region, Scan, clip, counts, gauge, lines, region

_HEARD = """
SELECT COUNT(*), SUM(called = 1), SUM(reason LIKE 'look%' OR reason = 'owner_only'),
       SUM(reason = 'unnoticed'), MAX(created_at)
FROM messages WHERE role = 'user' AND created_at > ?
"""
_UNNOTICED = """
SELECT chat_id, sender_name, text, created_at FROM messages
WHERE role = 'user' AND reason = 'unnoticed' AND created_at > ? ORDER BY id DESC LIMIT 6
"""
_TALK = """
SELECT chat_id, SUM(role = 'user'), SUM(role = 'assistant'), MAX(created_at)
FROM messages WHERE role IN ('user', 'assistant') AND created_at > ?
GROUP BY chat_id ORDER BY MAX(id) DESC LIMIT 8
"""
_LAST_DID = """
SELECT MAX(COALESCE((SELECT MAX(created_at) FROM messages WHERE role = 'assistant'), 0),
           COALESCE((SELECT MAX(at) FROM thoughts WHERE pull != ''), 0),
           COALESCE((SELECT value FROM marks WHERE name = 'own_busy'), 0))
"""


def state(scan: Scan) -> dict[str, Any]:
    """In one line, above everything: does she sleep, how awake and in what mood."""
    tired = scan.tiredness
    if not tired.rhythm.kept():
        return {}
    now = tired.rhythm.state(scan.now)
    alertness = tired.alertness(scan.now)
    return {
        "asleep": now.asleep,
        "up": tired.rhythm.up(now, scan.now),
        "woke": now.woke,
        "turns": tired.rhythm.turns(scan.now),
        "alertness": round(alertness, 3),
        "mood": round(mood(scan.db, scan.now, alertness), 3),
    }


def hypothalamus(scan: Scan) -> Region:
    rhythm = scan.tiredness.rhythm
    if not rhythm.kept():
        return region()
    now = rhythm.state(scan.now)
    did = max(scan.db.rows(_LAST_DID)[0][0], now.woke)
    bored = 0.0 if now.asleep else (boredom.level(scan.now - did) - 1) / 2
    return region(
        gauge("pressure", now.pressure, mark=rhythm.threshold(now)),
        gauge("boredom", bored),
        counts("clock", {"peak": round(now.peak * 60)}),
        at=now.asleep or now.woke,
    )


def stem(scan: Scan) -> Region:
    now = state(scan)
    if not now:
        return region()
    return region(
        gauge("alertness", now["alertness"]),
        gauge("mood", now["mood"], least=-1.0),
        lines("version", _version(scan)),
        at=scan.db.rows("SELECT at FROM rhythm")[0][0],
    )


def thalamus(scan: Scan) -> Region:
    heard, called, caught, missed, last = scan.db.rows(_HEARD, scan.now - DAY)[0]
    found = {"heard": heard, "called": called, "caught": caught, "unnoticed": missed}
    passed = scan.db.rows(_UNNOTICED, scan.now - 3 * DAY)
    return region(
        counts("attention", found),
        lines(
            "unnoticed",
            (
                {"text": clip(text, 200), "who": who, "at": at, **scan.place(chat)}
                for chat, who, text, at in passed
            ),
        ),
        at=last or 0.0,
    )


def spinal(scan: Scan) -> Region:
    return region(
        lines(
            "talks",
            (
                {"came": came, "went": went, "at": at, **scan.place(chat)}
                for chat, came, went, at in scan.db.rows(_TALK, scan.now - 7 * DAY)
            ),
        )
    )


def _version(scan: Scan) -> list[dict[str, Any]]:
    path = scan.home / "plugins" / "vanessa" / "VERSION"
    return [{"text": path.read_text(encoding="utf-8").strip()}] if path.exists() else []
