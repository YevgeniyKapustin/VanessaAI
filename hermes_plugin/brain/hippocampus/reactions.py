"""Reactions in the journal. One to her own words is an answer to them."""

from __future__ import annotations

from dataclasses import dataclass

from ...db import Database
from ..basal_ganglia import deeds
from .fading import ALIVE, level
from .rows import insert

# Marks in ``reply_to_sender_id`` that the message reacted to is hers.
HERS = 0
# People who count: a feeling has no more strength than this.
_MOST = 5
# Of the reactions Telegram allows, those that say no or sorrow; the rest are warm.
_SAYS_NO = frozenset(
    ["👎", "😢", "😭", "💔", "😡", "🤬", "🤮", "💩", "🖕", "😱", "😨", "🥱", "🤡", "🤨"]
)


@dataclass(frozen=True, slots=True)
class Answer:
    """What came back to one message of hers."""

    chat_id: int
    # Who and with what, in the order they came.
    who: tuple[tuple[str, str], ...]
    text: str
    # Of the newest of them.
    at: float

    @property
    def strength(self) -> int:
        return min(_MOST, len(self.who))

    @property
    def sign(self) -> int:
        """1 or -1 by what the most of them say, 0 when they are even."""
        no = sum(emoji.replace("\ufe0f", "") in _SAYS_NO for _, emoji in self.who)
        yes = len(self.who) - no
        return (yes > no) - (no > yes)

    def level(self, now: float) -> float:
        return level(self.strength, now - self.at)


def record(
    db: Database,
    chat_id: int,
    message_id: int,
    user: tuple[int | None, str | None],
    emoji: str,
    sent: str | None = None,
) -> None:
    """``sent``: its words as she sent them, when the journal has no such message."""
    rows = db.rows(
        "SELECT text, sender_name, role FROM messages "
        "WHERE chat_id = ? AND message_id = ? AND role != 'reaction'",
        chat_id,
        message_id,
    )
    text, name, role = rows[0] if rows else (sent, None, sent and "assistant")
    hers = HERS if role == "assistant" else None
    insert(db, chat_id, None, "reaction", *user, emoji, message_id, hers, name, text)
    # Somebody else's on her words teaches her, also if it is taken back later.
    if hers == HERS and user[1] is not None:
        each = tuple((user[1], one) for one in emoji.split())
        sign = Answer(chat_id, each, "", 0).sign
        deeds.reacted(db, chat_id, message_id, user[0], sign, sent)


def take_back(db: Database, chat_id: int, message_id: int, user_id: int) -> None:
    """A person has one reaction on a message, the last."""
    db.write(
        "DELETE FROM messages WHERE chat_id = ? AND role = 'reaction' "
        "AND reply_to_message_id = ? AND sender_id = ?",
        chat_id,
        message_id,
        user_id,
    )


def answers(db: Database, since: float, only: int | None = None) -> list[Answer]:
    """Reactions to her messages after ``since``, one entry for each message."""
    rows = db.rows(
        "SELECT chat_id, reply_to_message_id, sender_name, text, reply_to_text, "
        "created_at FROM messages WHERE role = 'reaction' "
        "AND reply_to_sender_id = ? AND created_at > ? "
        "AND (? IS NULL OR chat_id = ?) ORDER BY id",
        HERS,
        since,
        only,
        only,
    )
    found: dict[tuple[int, int], list[tuple]] = {}
    for row in rows:
        found.setdefault((row[0], row[1]), []).append(row)
    return [
        Answer(
            chat_id,
            tuple((row[2] or "?", row[3]) for row in group),
            group[-1][4] or "",
            group[-1][5],
        )
        for (chat_id, _), group in found.items()
    ]


def alive(db: Database, now: float, only: int | None = None) -> list[Answer]:
    """Those she still feels, the strongest first."""
    # No live feeling is older than a day.
    found = [one for one in answers(db, now - 86400, only) if one.level(now) >= ALIVE]
    return sorted(found, key=lambda one: (-one.level(now), -one.at))
