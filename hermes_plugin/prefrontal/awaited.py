"""Whose word she waits for: an OK, a choice, an answer.

Her look back (`onward.py`) names it after every answer of hers. Kept in mind, a
bare "yes" hours later finds her knowing what it is about, and in her free time
she sees who still owes her a word. What she does about it is hers.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, tzinfo
from html import escape

from ..db import Database
from ..spinal_cord.inbound import Inbound

_WAITING = re.compile(r"^\W*WAITING FOR\b[\s:*]*(.+)$", re.IGNORECASE | re.MULTILINE)
_NOTHING = ("nothing", "ничего")
_LENGTH = 200
# A person does not wait forever either.
_FADES = timedelta(days=7)


def waited_for(look: str) -> str:
    """What the look back says she waits for; empty when it is nothing."""
    found = _WAITING.search(look.replace("`", ""))
    what = found[1].strip(" .*<>") if found else ""
    return "" if what.casefold().startswith(_NOTHING) else what[:_LENGTH]


class Awaited:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone

    def settle(self, message: Inbound, what: str = "") -> None:
        """She has answered this person: the old wait is over, ``what`` is the new."""
        chat, person = message.chat_id, message.sender_id
        self._db.write(
            "DELETE FROM awaited WHERE chat_id = ? AND user_id = ?", chat, person
        )
        if what:
            self._db.write(
                "INSERT OR REPLACE INTO awaited (chat_id, user_id, name, what, since) "
                "VALUES (?, ?, ?, ?, ?)",
                chat,
                person,
                message.sender_name,
                what,
                time.time(),
            )

    def lines(self, chat_id: int) -> list[str]:
        rows = self._db.rows(
            "SELECT what, name, since FROM awaited "
            "WHERE chat_id = ? AND since > ? ORDER BY since",
            chat_id,
            time.time() - _FADES.total_seconds(),
        )
        return [
            f"{escape(what, quote=False)} (since {self._local(since)}, "
            f"your talk with {escape(name, quote=False)})"
            for what, name, since in rows
        ]

    def shown(self, chat_id: int) -> str:
        """For a talk in this chat."""
        lines = [f"- {line}" for line in self.lines(chat_id)]
        if not lines:
            return ""
        return "<you_wait_for>\n{}\n</you_wait_for>".format("\n".join(lines))

    def _local(self, moment: float) -> str:
        return f"{datetime.fromtimestamp(moment, self._zone):%d.%m %H:%M}"
