"""What stirs in her by itself and fades by itself.

She does not decide to feel, and no call of the model is made for it: her quick look
at a group message and her look back after an answer each end with a line on it. A
feeling stays with her for some hours and colours her next talks, the newest one
about a person in place of the one before. In the night she sees those of the day.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, tzinfo
from html import escape

from ..config.settings import settings
from ..db import Database
from ..spinal_cord.inbound import Inbound

# On a line of its own in any case, in the middle of a line only in capitals: a line
# of hers that goes to the chat must not carry it along.
_FELT = re.compile(r"(?:^[ \t*`>-]*(?i:felt)|[ \t*`]*\bFELT)[ \t*]*:(.*)", re.MULTILINE)
_NOTHING = frozenset({"", "nothing", "none", "ничего"})
_LENGTH = 120
_LASTS = timedelta(hours=6)
_KEPT = timedelta(days=7)
_SHOWN, _OF_DAY = 5, 40


def take_out(answer: str) -> tuple[str, str]:
    """The answer without the line on her feeling, and the feeling."""
    found = _FELT.search(answer)
    if found is None:
        return answer, ""
    felt = found[1].strip(" \t.*`<>—-")
    felt = "" if felt.casefold() in _NOTHING else felt[:_LENGTH]
    return _FELT.sub("", answer).strip(), felt


class Feelings:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone

    def stir(self, message: Inbound, felt: str) -> None:
        if not felt:
            return
        now = time.time()
        self._db.write(
            "INSERT INTO feelings (chat_id, user_id, name, felt, at) "
            "VALUES (?, ?, ?, ?, ?)",
            message.chat_id,
            message.sender_id,
            message.sender_name,
            felt,
            now,
        )
        self._db.write("DELETE FROM feelings WHERE at < ?", now - _KEPT.total_seconds())

    def shown(self, chat_id: int) -> str:
        """What she still feels, for a talk in this chat; 0: for a time of her own."""
        rows = self._db.rows(
            # SQLite takes the other columns from the row with MAX(id).
            "SELECT chat_id, name, felt, at, MAX(id) FROM feelings WHERE at > ? "
            "AND (? OR chat_id = ?) GROUP BY chat_id, user_id "
            "ORDER BY MAX(id) DESC LIMIT ?",
            time.time() - _LASTS.total_seconds(),
            int(settings.other_chats or not chat_id),
            chat_id,
            _SHOWN,
        )
        lines = [self._line(row, chat_id) for row in reversed(rows)]
        if not lines:
            return ""
        return "<you_feel>\nIt came by itself and fades by itself.\n{}\n</you_feel>".format(
            "\n".join(lines)
        )

    def of_day(self, since: float) -> str:
        """All that stirred since she last slept."""
        rows = self._db.rows(
            "SELECT chat_id, name, felt, at FROM feelings WHERE at > ? "
            "ORDER BY id DESC LIMIT ?",
            since,
            _OF_DAY,
        )
        lines = [self._line(row, 0) for row in reversed(rows)]
        if not lines:
            return ""
        return "<felt_today>\n{}\n</felt_today>".format("\n".join(lines))

    def _line(self, row: tuple, here: int) -> str:
        chat_id, name, felt, at = row[:4]
        where = "" if chat_id == here else _place(chat_id)
        moment = f"{datetime.fromtimestamp(at, self._zone):%H:%M}"
        who, what = escape(name, quote=False), escape(felt, quote=False)
        return f"- {moment}, {who}{where}: {what}"


def _place(chat_id: int) -> str:
    return " (in private)" if chat_id > 0 else " (in a group)"
