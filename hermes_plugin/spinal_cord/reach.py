"""Where she can write first, and where she can only answer."""

from __future__ import annotations

# The numbers an app's chats and people get: above every Telegram id, and still a
# whole number in the browser.
FIRST_IN_APP = 8_000_000_000_000_000


def only_answers(chat_id: int) -> bool:
    """Nothing can be sent to an app that has not asked."""
    return chat_id > FIRST_IN_APP
