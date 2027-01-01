"""The stream of her thoughts: what came to her by itself and whether it pulled her."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, tzinfo
from html import escape

from ...db import Database
from ..hippocampus.traces import block

_KEPT = timedelta(days=30).total_seconds()
# What of it is still with her in a talk.
_RECENT = timedelta(hours=6).total_seconds()


class Stream:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone

    def add(self, what: str, pull: str) -> None:
        """``pull``: empty when the thought just passed."""
        now = time.time()
        self._db.write(
            "INSERT INTO thoughts (at, what, pull) VALUES (?, ?, ?)", now, what, pull
        )
        self._db.write("DELETE FROM thoughts WHERE at < ?", now - _KEPT)

    def last(self) -> float:
        return self._db.rows("SELECT MAX(at) FROM thoughts")[0][0] or 0.0

    def last_followed(self) -> float:
        sql = "SELECT MAX(at) FROM thoughts WHERE pull != ''"
        return self._db.rows(sql)[0][0] or 0.0

    def followed_since(self, moment: float) -> int:
        sql = "SELECT COUNT(*) FROM thoughts WHERE pull != '' AND at > ?"
        return self._db.rows(sql, moment)[0][0]

    def shown(self, limit: int) -> str:
        """The last few of the last hours, the newest at the end."""
        rows = self._db.rows(
            "SELECT at, what, pull FROM thoughts WHERE at > ? ORDER BY id DESC LIMIT ?",
            time.time() - _RECENT,
            limit,
        )
        lines = "\n".join(self._line(*row) for row in reversed(rows))
        opening = "What you have been thinking and doing by yourself."
        return block("you_thought", opening, lines)

    def _line(self, at: float, what: str, pull: str) -> str:
        then = f" It pulled you to: {pull}" if pull else ""
        moment = f"{datetime.fromtimestamp(at, self._zone):%H:%M}"
        return f"- {moment}: {escape(what + then, quote=False)}"
