"""What she means to do in a free time to come: her intentions, with a time."""

from __future__ import annotations

from datetime import datetime, tzinfo
from html import escape

from ...db import Database

_AHEAD = 5
_LENGTH = 200


class Plans:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone

    def add(self, at: float, about: str) -> None:
        self._db.write("INSERT INTO plans (at, about) VALUES (?, ?)", at, about)

    def due(self, now: float) -> bool:
        return bool(self._db.rows("SELECT 1 FROM plans WHERE at <= ? LIMIT 1", now))

    def ahead(self, now: float) -> bool:
        """She has picked a moment still to come for her next free time."""
        return bool(self._db.rows("SELECT 1 FROM plans WHERE at > ? LIMIT 1", now))

    def take(self, now: float) -> str:
        """The plans whose time has come, as a block; they are used up."""
        rows = self._db.rows(
            "SELECT id, at, about FROM plans WHERE at <= ? ORDER BY at", now
        )
        for row_id, _, _ in rows:
            self._db.write("DELETE FROM plans WHERE id = ?", row_id)
        if not rows:
            return ""
        lines = [self._line(at, about) for _, at, about in rows]
        return "<your_plans>\n{}\n</your_plans>".format("\n".join(lines))

    def shown_ahead(self, now: float) -> str:
        """The plans still to come: a person knows them in any talk."""
        rows = self._db.rows(
            "SELECT at, about FROM plans WHERE at > ? ORDER BY at LIMIT ?", now, _AHEAD
        )
        if not rows:
            return ""
        lines = [
            self._line(at, escape(about[:_LENGTH], quote=False)) for at, about in rows
        ]
        return (
            "<your_plans_ahead>\nWhat you mean to do in your own free time.\n"
            "{}\n</your_plans_ahead>".format("\n".join(lines))
        )

    def _line(self, at: float, about: str) -> str:
        return f"- {datetime.fromtimestamp(at, self._zone):%d.%m %H:%M}: {about}"
