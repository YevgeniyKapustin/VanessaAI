"""What goes on in her other chats: she is one person in all of them."""

from __future__ import annotations

import time
from datetime import timedelta, tzinfo
from html import escape

from ...spinal_cord.signal import is_group
from ..hippocampus.journal import Journal
from .lines import line

# How far back she keeps the other talks in mind, and how much of each.
_RECENT = timedelta(hours=6)
_PER_CHAT = 12
_CHATS = 6

_ABOUT = """You are one and the same person in every chat. This is what went on
lately in your other chats. A private chat is between you and that person: what
is said there is normally expected to stay there, the way a friend keeps what
was told to them alone. A group is seen by everybody in it."""


def recent_talks(journal: Journal, chat_id: int) -> list[tuple[int, list]]:
    """The last messages of her other lively chats."""
    since = time.time() - _RECENT.total_seconds()
    talks = []
    for other in journal.active_chats(since, besides=chat_id)[:_CHATS]:
        talk = [
            item
            for item in journal.log(other, _PER_CHAT)
            if item.created_at is None or item.created_at.timestamp() >= since
        ]
        if talk:
            talks.append((other, talk))
    return talks


def elsewhere(journal: Journal, chat_id: int, zone: tzinfo) -> str:
    titles = journal.groups()
    blocks = []
    for other, talk in recent_talks(journal, chat_id):
        lines = "\n".join(line(item, zone) for item in talk)
        blocks.append(f"{opening(other, titles, talk)}\n{lines}\n</chat>")
    if not blocks:
        return ""
    return "<other_chats>\n{}\n{}\n</other_chats>".format(_ABOUT, "\n".join(blocks))


def opening(chat_id: int, titles: dict[int, str], talk: list) -> str:
    """Where a talk was: a group everybody sees, or a private chat."""
    if is_group(chat_id):
        title = escape(titles.get(chat_id) or "untitled")
        return f'<chat type="group" title="{title}">'
    names = [item.sender_name for item in talk if item.role == "user"]
    name = escape(names[-1] if names else "?")
    return f'<chat type="private" with="{name}">'
