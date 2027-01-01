"""What she should know before she speaks first: the hour, the chat, her record.

No rule is drawn from it in code. She reads it and decides herself whether now
is the moment, later is better, or it is not worth saying at all.
"""

from __future__ import annotations

from datetime import datetime, tzinfo
from html import escape

from ....db import Database
from ...accumbens.log import InitiativeLog, Said

_OWN_SHOWN = 5
_HOUR, _TWO_DAYS = 60, 48


def _span(seconds: float) -> str:
    minutes = int(seconds // 60)
    if minutes < _HOUR:
        return f"{minutes} min"
    hours = minutes // _HOUR
    return f"{hours} h" if hours < _TWO_DAYS else f"{hours // 24} days"


def _fate(item: Said) -> str:
    if not item.came:
        return "no answer yet"
    name, _, text = item.came.partition(": ")
    after = "" if item.took is None else f" after {_span(item.took)}"
    return (
        f"answered by {escape(name, quote=False)}{after}: {escape(text, quote=False)}"
    )


class Situation:
    def __init__(self, db: Database, log: InitiativeLog, zone: tzinfo) -> None:
        self._db = db
        self._log = log
        self.zone = zone

    def describe(self, chat_id: int, now: float) -> str:
        local = datetime.fromtimestamp(now, self.zone)
        lines = [
            f"Local time in the chat: {local:%A %d.%m %H:%M}.",
            self._last_message(chat_id, now),
            "What you wrote on your own lately, nobody asking:",
        ]
        lines += [f"- {line}" for line in self.own(chat_id, now)] or ["- nothing yet"]
        return "\n".join(lines)

    def own(self, chat_id: int, now: float) -> list[str]:
        """What she wrote there with nobody asking, and whether anybody cared."""
        return [self._own(item, now) for item in self._log.recent(chat_id, _OWN_SHOWN)]

    def _last_message(self, chat_id: int, now: float) -> str:
        rows = self._db.rows(
            "SELECT created_at, COALESCE(sender_name, 'you') FROM messages "
            "WHERE chat_id = ? AND role IN ('user', 'assistant') "
            "ORDER BY id DESC LIMIT 1",
            chat_id,
        )
        if not rows:
            return "The chat has no messages yet."
        at, name = rows[0]
        return f"Last message in the chat: {_span(now - at)} ago, from {escape(name)}."

    @staticmethod
    def _own(item: Said, now: float) -> str:
        text = escape(" ".join(item.text.split())[:200], quote=False)
        hope = escape(item.expected, quote=False)
        known = (f"you expected: {hope}" if hope else "", _fate(item))
        return (
            f"{_span(now - item.sent_at)} ago: "
            f"«{text}» ({'; '.join(filter(None, known))})"
        )
