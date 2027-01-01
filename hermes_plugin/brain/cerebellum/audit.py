"""Her self-audit: a task of her own that she starts whenever she sees fit."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from ...db import Database
from ..prefrontal.schedule import Posts

_MARK = "audit_seeded"
_WISH = (
    "check yourself from time to time: when you feel something went wrong, "
    "after a strange day, or when it has been a while"
)


def seed_audit(
    db: Database, posts: Posts, owner_id: int, home: Path, data: Path
) -> None:
    """Give her the self-audit once; after that it is hers to keep or let go."""
    if not owner_id or db.mark(_MARK):
        return
    text = (
        Path(__file__)
        .with_name("audit.md")
        .read_text(encoding="utf-8")
        .replace("{logs}", str(home / "logs"))
        .replace("{db}", str(data / "data.db"))
    )
    now = datetime.now(posts.zone).isoformat(timespec="minutes")
    posts.add(owner_id, text, wish=_WISH, first=now, created_by=owner_id, task=True)
    db.set_mark(_MARK, 1)
