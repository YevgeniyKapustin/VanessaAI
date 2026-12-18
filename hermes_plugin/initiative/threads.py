"""Things people are waiting for: an interview, an exam, a trip.

The learning pass finds them in the talk. When the outcome should be known,
she may ask on her own how it went.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from typing import Any

from ..db import Database

# Housekeeping only: she has long decided about these, or never will.
_STALE = timedelta(days=14).total_seconds()
# Two threads of one person this close in time are the same thing.
_SAME = timedelta(hours=12).total_seconds()
_ABOUT_LIMIT = 300


@dataclass(frozen=True, slots=True)
class Thread:
    id: int
    chat_id: int
    user_id: int
    about: str
    due: float


class Threads:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone

    def now_text(self) -> str:
        """The local time for the model, so «завтра» becomes a date."""
        return f"{datetime.now(self._zone):%Y-%m-%d %A %H:%M}"

    def take(self, items: list[dict[str, Any]], humans: set, chat_id: int) -> None:
        """Store what the learning pass found; a bad item is skipped."""
        for item in items:
            raw_id = str(item.get("id") or "")
            user_id = int(raw_id) if raw_id.isdigit() else None
            about = str(item.get("about") or "").strip()[:_ABOUT_LIMIT]
            due = self._parse_time(str(item.get("check") or ""))
            if user_id in humans and about and due is not None:
                self._add(chat_id, user_id, about, due)

    def when(self, thread: Thread) -> str:
        return f"{datetime.fromtimestamp(thread.due, self._zone):%A %d.%m %H:%M}"

    def due(self, chat_id: int, now: float) -> list[Thread]:
        self._db.write("DELETE FROM open_threads WHERE due < ?", now - _STALE)
        rows = self._db.rows(
            "SELECT id, chat_id, user_id, about, due FROM open_threads "
            "WHERE chat_id = ? AND due <= ? ORDER BY due",
            chat_id,
            now,
        )
        return [Thread(*row) for row in rows]

    def close(self, thread: Thread) -> None:
        self._db.write("DELETE FROM open_threads WHERE id = ?", thread.id)

    def _add(self, chat_id: int, user_id: int, about: str, due: float) -> None:
        if due < time.time():
            return
        same = self._db.rows(
            "SELECT 1 FROM open_threads WHERE chat_id = ? AND user_id = ? "
            "AND due BETWEEN ? AND ?",
            chat_id,
            user_id,
            due - _SAME,
            due + _SAME,
        )
        if same:
            return
        self._db.write(
            "INSERT INTO open_threads (chat_id, user_id, about, due, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            chat_id,
            user_id,
            about,
            due,
            time.time(),
        )

    def _parse_time(self, text: str) -> float | None:
        try:
            moment = datetime.fromisoformat(text.strip())
        except ValueError:
            return None
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=self._zone)
        return moment.timestamp()
