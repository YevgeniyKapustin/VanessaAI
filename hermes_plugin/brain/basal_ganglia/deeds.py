"""Which deed of hers an outcome is about, so that it can teach.

What cannot be tied to a deed teaches nothing, and silence is no verdict.
"""

from __future__ import annotations

import re
import time

from ...db import Database
from ...spinal_cord.marks import VOICE
from ...spinal_cord.signal import Signal, is_group
from ..amygdala import attitude
from ..hippocampus.traces import Felt
from . import habits

# What answers her without naming a message is about her last one, not older.
_DAY = 86400
# The paragraphs, sticker and picture of one answer go out within so long.
_ONE_ANSWER = 60
# So many of her last messages are searched for the words of one.
_SEARCHED = 50
_FORMS = (("[sticker:", "sticker"), ("[photo ", "photo"), (VOICE, "voice"))
# Parts of her answers that the journal has an id of.
_KNOWN = ("[sticker:", VOICE)
_HERS = (
    "SELECT id, message_id, text, created_at FROM messages "
    "WHERE chat_id = ? AND role = 'assistant' "
)

# id, message id, text, when.
type Row = tuple[int, int | None, str, float]


def came_out(db: Database, message: Signal, felt: Felt) -> None:
    """Better or worse than she expected, by the message that brought it."""
    _, strength, sign = felt
    if not sign:
        return
    row = _answered(db, message)
    if row:
        _teach(db, message.chat_id, row, sign, strength)


def reacted(
    db: Database,
    chat_id: int,
    message_id: int,
    user_id: int | None,
    sign: int,
    sent: str | None,
) -> None:
    """Somebody's reaction to a message of hers, as it comes."""
    if not sign or not db.write(
        "INSERT OR IGNORE INTO weighed VALUES (?, ?, ?, ?)",
        chat_id,
        message_id,
        user_id or 0,
        sign,
    ):
        return
    if user_id:
        attitude.felt(db, user_id, sign, 1)
    row = _named(db, chat_id, message_id, sent)
    if row:
        _teach(db, chat_id, row, sign, 1)


def _teach(db: Database, chat_id: int, row: Row, sign: int, strength: int) -> None:
    for act in _acts(db, chat_id, row):
        habits.learn(db, act, chat_id, sign, strength)


def _answered(db: Database, message: Signal) -> Row | None:
    """The message of hers the other one answers."""
    if message.reply_to_message_id and message.reply_to_bot:
        return _named(
            db, message.chat_id, message.reply_to_message_id, message.reply_to_text
        )
    if message.reply_to_message_id:
        return None
    rows = db.rows(
        f"{_HERS}AND created_at > ? AND id < COALESCE((SELECT id FROM messages "  # noqa: S608 - constants only
        "WHERE chat_id = ? AND message_id = ? AND role = 'user'), id + 1) "
        "ORDER BY id DESC LIMIT 1",
        message.chat_id,
        time.time() - _DAY,
        message.chat_id,
        message.message_id,
    )
    return rows[0] if rows else None


def _named(db: Database, chat_id: int, message_id: int, text: str | None) -> Row | None:
    """By its id, or by its words: her answers in a talk have no id here."""
    rows = db.rows(f"{_HERS}AND message_id = ?", chat_id, message_id)
    wanted = _bare(text or "")
    if rows or not wanted:
        return rows[0] if rows else None
    rows = db.rows(
        f"{_HERS}AND message_id IS NULL ORDER BY id DESC LIMIT ?",
        chat_id,
        _SEARCHED,
    )
    return next((row for row in rows if wanted in _bare(row[2])), None)


def _bare(text: str) -> str:
    """The channel drops her markup: the words alone are compared."""
    return "".join(re.findall(r"\w+", text.casefold()))


def _acts(db: Database, chat_id: int, row: Row) -> tuple[str, ...]:
    """What she did with it; empty when that is not known or teaches nothing."""
    kind = _own_kind(db, chat_id, row)
    if kind == "planned":
        return ()
    # Sent by id, yet neither of her own nor one of these: a file or a notice.
    if not kind and row[1] is not None and not row[2].startswith(_KNOWN):
        return ()
    deed = "first" if kind else _in_talk(db, chat_id, row)
    return (deed, *_forms(db, chat_id, row)) if deed else ()


def _own_kind(db: Database, chat_id: int, row: Row) -> str:
    """Of the message of her own it is a part of; empty when of none."""
    if row[1] is None:
        return ""
    rows = db.rows(
        "SELECT kind FROM initiatives WHERE chat_id = ? AND message_id <= ? "
        "AND sent_at BETWEEN ? AND ? ORDER BY message_id DESC LIMIT 1",
        chat_id,
        row[1],
        row[3] - 1,
        row[3] + _ONE_ANSWER,
    )
    return rows[0][0] if rows else ""


def _in_talk(db: Database, chat_id: int, row: Row) -> str:
    """Whether the message she answered called her."""
    rows = db.rows(
        "SELECT called FROM messages WHERE chat_id = ? AND id < ? AND role = 'user' "
        "AND replied = 1 AND created_at > ? ORDER BY id DESC LIMIT 1",
        chat_id,
        row[0],
        row[3] - _DAY,
    )
    if not rows or rows[0][0] is None:
        return ""
    return "answered" if rows[0][0] or not is_group(chat_id) else "joined"


def _forms(db: Database, chat_id: int, row: Row) -> tuple[str, ...]:
    rows = db.rows(
        f"{_HERS}AND id BETWEEN ? AND ? AND created_at BETWEEN ? AND ?",
        chat_id,
        row[0] - 20,
        row[0] + 20,
        row[3] - _ONE_ANSWER,
        row[3] + _ONE_ANSWER,
    )
    return tuple(
        form for mark, form in _FORMS if any(r[2].startswith(mark) for r in rows)
    )
