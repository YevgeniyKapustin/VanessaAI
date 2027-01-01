"""One message as her brain gets it: who, what, alone or among people.

Whatever channel it came by, the nerve of that channel makes this of it. Past the
spinal cord nobody asks for the channel.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime

from .body import NOWHERE, Place


@dataclass(frozen=True, slots=True)
class Signal:
    chat_id: int
    private: bool
    sender_id: int
    sender_name: str
    text: str
    message_id: int | None = None
    sender_is_bot: bool = False
    is_command: bool = False
    for_other_bot: bool = False
    is_edit: bool = False
    mentions_bot: bool = False
    reply_to_bot: bool = False
    reply_to_message_id: int | None = None
    reply_to_sender_id: int | None = None
    reply_to_sender_name: str | None = None
    reply_to_text: str | None = None
    # A turn may take it up long after: a photo waits for the end of her work.
    sent_at: datetime | None = None
    # Files with the pictures that came with it.
    pictures: tuple[str, ...] = ()
    # What her body can do where it came from.
    place: Place = NOWHERE
    # A voice message: how to hear what was said; None for any other.
    hear: Callable[[], Awaitable[str | None]] | None = field(
        default=None, compare=False
    )
    # Its pictures are its own, not of a message it quotes.
    shows: bool = False
    # Where her body is and what it sees, where she has one.
    around: str = ""
    # Once heard or seen: ``text`` without what was said or shown.
    written: str | None = None


def is_group(chat_id: int) -> bool:
    """Every nerve numbers groups below zero and talks with one person above it."""
    return chat_id < 0


def bot_label(name: str | None) -> str:
    """Other bots keep this label everywhere, so a prompt never reads them as people."""
    clean = (name or "").strip().lstrip("@") or "no name"
    return clean if clean.startswith("[bot ") else f"[bot {clean}]"


def addressed(message: Signal) -> bool:
    """Tagged or answered: somebody speaks to her, her full turn decides."""
    return message.private or message.mentions_bot or message.reply_to_bot


def answers_other(message: Signal) -> str | None:
    """Whom the message answers, when it is neither her nor its own sender.

    Only with the quoted text: in a forum every message "answers" the topic.
    """
    own = message.reply_to_sender_id == message.sender_id
    if addressed(message) or own or not message.reply_to_text:
        return None
    return " ".join((message.reply_to_sender_name or "").split()) or None
