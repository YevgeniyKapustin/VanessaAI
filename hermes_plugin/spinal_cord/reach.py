"""Where she can write first, where she can only answer, and where she is heard."""

from __future__ import annotations

# The numbers an app's chats and people get: above every Telegram id, and still a
# whole number in the browser. The rooms of a body go as far below zero.
FIRST_IN_APP = 8_000_000_000_000_000


def only_answers(chat_id: int) -> bool:
    """Nothing can be sent to an app that has not asked."""
    return chat_id > FIRST_IN_APP


def begins(chat_id: int) -> bool:
    """A chat where people read her, and where she may also begin by herself."""
    return 0 < abs(chat_id) < FIRST_IN_APP


def is_heard(chat_id: int) -> bool:
    """A room where people hear each other: nothing is written there."""
    return chat_id < -FIRST_IN_APP
