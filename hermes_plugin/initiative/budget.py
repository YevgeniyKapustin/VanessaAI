"""When she may speak first: rarely, not at night, never into a live talk."""

from __future__ import annotations

from datetime import datetime, timedelta, tzinfo

from ..config.settings import settings
from ..db import Database
from .log import InitiativeLog

_NIGHT_FROM, _NIGHT_TO = 23, 9
# Somebody wrote this recently: the talk is still going.
_LIVE = timedelta(minutes=15).total_seconds()
_BASE_GAP = timedelta(hours=4).total_seconds()
_MAX_GAP = timedelta(days=7).total_seconds()
_DAY = timedelta(days=1).total_seconds()


class Budget:
    def __init__(self, db: Database, log: InitiativeLog, zone: tzinfo) -> None:
        self._db = db
        self._log = log
        self._zone = zone

    def may_speak(self, chat_id: int, now: float) -> bool:
        per_day = settings.initiative_per_day
        if per_day <= 0 or self._night(now) or self._live(chat_id, now):
            return False
        if self._log.count_since(chat_id, now - _DAY) >= per_day:
            return False
        last = self._log.last_at(chat_id)
        return last is None or now - last >= self.gap(chat_id)

    def gap(self, chat_id: int) -> float:
        """Doubles with every message in a row that nobody noticed."""
        misses = self._log.misses_in_row(chat_id)
        return min(_BASE_GAP * 2**misses, _MAX_GAP)

    def _night(self, now: float) -> bool:
        hour = datetime.fromtimestamp(now, self._zone).hour
        return hour >= _NIGHT_FROM or hour < _NIGHT_TO

    def _live(self, chat_id: int, now: float) -> bool:
        rows = self._db.rows(
            "SELECT MAX(created_at) FROM messages WHERE chat_id = ? "
            "AND role IN ('user', 'assistant')",
            chat_id,
        )
        last = rows[0][0] if rows else None
        return last is not None and now - last < _LIVE
