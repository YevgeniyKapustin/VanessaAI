"""The stream of her thoughts: what came to her by itself and whether it pulled her."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, tzinfo
from html import escape

from ...db import Database
from ..hippocampus.stems import alike
from ..hippocampus.traces import block

_KEPT = timedelta(days=30).total_seconds()
# What of it is still with her in a talk.
_RECENT = timedelta(hours=6).total_seconds()
# From so much in common a thought was about that very thing.
_ABOUT = 0.3
# Of what came of a turn of hers: what is kept, and what the night is told.
_CAME, _SHORT = 300, 150
# So many of her own doings the night is told of.
_DONE = 10


class Stream:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone

    def add(self, what: str, pull: str) -> None:
        """``pull``: empty when the thought just passed."""
        now = time.time()
        self._db.write(
            "INSERT INTO thoughts (at, what, pull, felt) VALUES (?, ?, ?, ?)",
            now,
            what,
            pull,
            not pull,
        )
        self._db.write("DELETE FROM thoughts WHERE at < ?", now - _KEPT)

    def ended(self, came: str) -> None:
        """Her turn after the last thought that pulled her is over, and this came."""
        self._db.write(
            "UPDATE thoughts SET came = ? "
            "WHERE id = (SELECT MAX(id) FROM thoughts WHERE pull != '')",
            " ".join(came.split())[:_CAME],
        )

    def unfelt(self) -> tuple[int, str, str] | None:
        """The number, the pull and what came of it; nothing came of a failed turn.
        Ask only when no turn of hers is on."""
        rows = self._db.rows(
            "SELECT id, pull, came FROM thoughts WHERE felt = 0 ORDER BY id LIMIT 1"
        )
        return rows[0] if rows else None

    def felt(self, number: int) -> None:
        self._db.write("UPDATE thoughts SET felt = 1 WHERE id = ?", number)

    def done(self, since: float) -> str:
        """What she did by herself since then, for the night."""
        rows = self._db.rows(
            "SELECT at, pull, came FROM thoughts WHERE pull != '' AND at > ? "
            "ORDER BY id DESC LIMIT ?",
            since,
            _DONE,
        )
        lines = "\n".join(self._deed(*row) for row in reversed(rows))
        return block("you_did_by_yourself", "", lines)

    def _deed(self, at: float, pull: str, came: str) -> str:
        moment = f"{datetime.fromtimestamp(at, self._zone):%H:%M}"
        text = f"{pull[:_SHORT]}. What came of it: {came[:_SHORT] or 'nothing'}"
        return f"- {moment}: {escape(text, quote=False)}"

    def last(self) -> float:
        return self._db.rows("SELECT MAX(at) FROM thoughts")[0][0] or 0.0

    def last_followed(self) -> float:
        sql = "SELECT MAX(at) FROM thoughts WHERE pull != ''"
        return self._db.rows(sql)[0][0] or 0.0

    def followed_since(self, moment: float) -> int:
        sql = "SELECT COUNT(*) FROM thoughts WHERE pull != '' AND at > ?"
        return self._db.rows(sql, moment)[0][0]

    def lately(self, about: str) -> int:
        """How many of her last thoughts were of this: one tires of the same."""
        sql = "SELECT what, pull FROM thoughts WHERE at > ?"
        rows = self._db.rows(sql, time.time() - _RECENT)
        return sum(alike(about, f"{what} {pull}") >= _ABOUT for what, pull in rows)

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
