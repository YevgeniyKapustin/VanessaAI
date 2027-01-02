"""What she keeps: her days, notes, people, pictures and skills."""

from __future__ import annotations

from collections.abc import Iterator

from ...brain.hippocampus.world_text import read
from .base import DAY, Region, Row, Scan, clip, counts, lines, region

_PEOPLE = """
SELECT p.name, p.portrait, (SELECT MAX(created_at) FROM messages
                            WHERE sender_id = p.user_id) AS last
FROM people p ORDER BY last IS NULL, last DESC LIMIT 30
"""
_KNOWN = "SELECT COUNT(*), SUM(portrait != '') FROM people"
_NOTES = """
SELECT n.kind, n.title, n.body, n.created_at, COALESCE(p.name, '') FROM notes n
LEFT JOIN people p ON p.user_id = n.user_id ORDER BY n.id DESC LIMIT 8
"""
_PHOTOS = """
SELECT chat_id, sender_name, caption, created_at FROM photos
WHERE caption != '' ORDER BY id DESC LIMIT 6
"""
_SKILLS = 8
# A bot of an older version has no such table yet.
_HAS_WORLDS = "SELECT 1 FROM sqlite_master WHERE name = 'worlds'"
_WORLDS = "SELECT name, map, at FROM worlds ORDER BY at DESC LIMIT 6"


def hippocampus(scan: Scan) -> Region:
    days = [
        {"day": day, "text": clip(what), "at": at}
        for day, what, at in scan.db.rows(
            "SELECT day, what, at FROM days WHERE what != '' ORDER BY day DESC LIMIT 7"
        )
    ]
    kinds = scan.db.rows(
        "SELECT kind, COUNT(*) FROM notes GROUP BY kind ORDER BY 2 DESC"
    )
    return region(
        lines("on_mind", days[:1]),
        lines("days", days[1:]),
        counts("notes", dict(kinds)),
        lines(
            "noted",
            (
                {"text": clip(body, 400), "title": title, "kind": kind, "who": who}
                | {"at": at}
                for kind, title, body, at, who in scan.db.rows(_NOTES)
            ),
        ),
        lines("worlds", _worlds(scan)),
        at=scan.db.rows("SELECT MAX(created_at) FROM messages")[0][0] or 0.0,
    )


def _worlds(scan: Scan) -> Iterator[Row]:
    """Where the body has been, and what stands there by memory."""
    if not scan.db.rows(_HAS_WORLDS):
        return
    for name, text, at in scan.db.rows(_WORLDS):
        things = ", ".join(thing.name for thing in read(name, text).things)
        yield {"title": name, "text": clip(things, 400), "at": at}


def temporal(scan: Scan) -> Region:
    known, drawn = scan.db.rows(_KNOWN)[0]
    return region(
        counts("known", {"people": known, "portraits": drawn}),
        lines(
            "people",
            (
                {"who": name, "text": clip(portrait), "at": last or 0.0}
                for name, portrait, last in scan.db.rows(_PEOPLE)
            ),
        ),
    )


def occipital(scan: Scan) -> Region:
    lately = "SELECT COUNT(*) FROM photos WHERE created_at > ?"
    return region(
        counts("looked", {"week": scan.db.rows(lately, scan.now - 7 * DAY)[0][0]}),
        lines(
            "photos",
            (
                {"text": clip(seen, 400), "who": who, "at": at, **scan.place(chat)}
                for chat, who, seen, at in scan.db.rows(_PHOTOS)
            ),
        ),
    )


def cerebellum(scan: Scan) -> Region:
    """A skill of hers is a folder, and it is trained when its text changes."""
    found = [
        {"text": path.parent.name, "at": path.stat().st_mtime}
        for path in (scan.home / "skills").rglob("SKILL.md")
    ]
    found.sort(key=_newest, reverse=True)
    return region(
        counts("skills", {"all": len(found)}), lines("trained", found[:_SKILLS])
    )


def _newest(row: Row) -> float:
    return row["at"]
