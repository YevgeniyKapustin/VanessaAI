"""One Telegram message as the gate sees it, read from a gateway event."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

_PLACEHOLDERS = {
    "photo": "[photo]",
    "sticker": "[sticker]",
    "video": "[video]",
    "voice": "[voice message]",
    "audio": "[audio]",
    "document": "[file]",
    "location": "[location]",
}
# «/status@SomeBot», also after a tag: the bot the command is meant for.
_COMMAND_FOR = re.compile(r"\s*(?:@\w+[\s,:-]*)*/[\w-]+@(\w+)")


@dataclass(frozen=True, slots=True)
class Inbound:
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
    bare_media: bool = False
    mentions_bot: bool = False
    mentions_other_user: bool = False
    reply_to_bot: bool = False
    reply_to_other_user: bool = False
    reply_to_message_id: int | None = None
    reply_to_sender_id: int | None = None
    reply_to_sender_name: str | None = None
    reply_to_text: str | None = None
    # A turn may take it up long after: a photo waits for the end of her work.
    sent_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class BotIdentity:
    id: int | None = None
    username: str = ""


def bot_label(name: str | None) -> str:
    """Other bots keep this label everywhere, so a prompt never reads them as people."""
    clean = (name or "").strip().lstrip("@") or "no name"
    return clean if clean.startswith("[bot ") else f"[bot {clean}]"


def addressed(message: Inbound) -> bool:
    """Tagged or answered: somebody speaks to her, her full turn decides."""
    return message.private or message.mentions_bot or message.reply_to_bot


def answers_other(message: Inbound) -> str | None:
    """Whom the message answers, when it is neither her nor its own sender.

    Only with the quoted text: in a forum every message "answers" the topic.
    """
    own = message.reply_to_sender_id == message.sender_id
    if addressed(message) or own or not message.reply_to_text:
        return None
    return " ".join((message.reply_to_sender_name or "").split()) or None


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _entities(raw: Any) -> dict[Any, str]:
    kinds = ["mention", "text_mention"]
    if getattr(raw, "text", None):
        return raw.parse_entities(kinds)
    if getattr(raw, "caption", None):
        return raw.parse_caption_entities(kinds)
    return {}


def _is_own(entity: Any, fragment: str, bot: BotIdentity) -> bool:
    if entity.type == "text_mention":
        return entity.user is not None and entity.user.id == bot.id
    return fragment.casefold() == f"@{bot.username.casefold()}"


def _names_bot(text: str, bot: BotIdentity) -> bool:
    """A plain-text tag, for a message that came without entities."""
    pattern = rf"(?<![\w@])@{re.escape(bot.username)}(?!\w)"
    return bool(bot.username) and re.search(pattern, text, re.IGNORECASE) is not None


def _for_other_bot(text: str, bot: BotIdentity) -> bool:
    command = _COMMAND_FOR.match(text)
    return bool(command) and command[1].casefold() != bot.username.casefold()


def _mentions(raw: Any, text: str, bot: BotIdentity) -> tuple[bool, bool]:
    """(the bot is tagged, somebody else is tagged)."""
    entities = _entities(raw)
    if not entities:
        return _names_bot(text, bot), False
    own = [_is_own(entity, fragment, bot) for entity, fragment in entities.items()]
    return any(own), not all(own)


def _reply_fields(raw: Any, bot: BotIdentity) -> dict[str, Any]:
    reply = getattr(raw, "reply_to_message", None)
    author = getattr(reply, "from_user", None)
    if author is None:
        return {}
    own = author.id == bot.id
    name = author.first_name or author.username
    text = reply.text or reply.caption
    return {
        "reply_to_bot": own,
        "reply_to_other_user": not own,
        "reply_to_message_id": reply.message_id,
        "reply_to_sender_id": author.id,
        "reply_to_sender_name": bot_label(name) if author.is_bot and not own else name,
        "reply_to_text": text.strip() if text else None,
    }


def from_event(event: Any, bot: BotIdentity) -> Inbound | None:
    """None when the event has no chat or no sender (service updates)."""
    source, raw = event.source, event.raw_message
    chat_id, sender_id = _int(source.chat_id), _int(source.user_id)
    if chat_id is None or sender_id is None:
        return None
    kind = event.message_type.value
    original = getattr(raw, "text", None) or getattr(raw, "caption", None) or ""
    # Hermes puts what it sees on a sticker into the text of the event.
    text = (event.text if kind in ("text", "sticker") else original) or original
    own, other = _mentions(raw, original, bot)
    name = source.user_name or str(sender_id)
    return Inbound(
        chat_id=chat_id,
        private=source.chat_type == "dm",
        sender_id=sender_id,
        sender_name=bot_label(name) if source.is_bot else name,
        text=text.strip() or _PLACEHOLDERS.get(kind, ""),
        message_id=_int(event.message_id),
        sender_is_bot=bool(source.is_bot),
        is_command=kind == "command" or text.lstrip().startswith("/"),
        for_other_bot=_for_other_bot(original, bot),
        is_edit=bool(getattr(event, "edit_revision", None)),
        bare_media=not text.strip() and kind in _PLACEHOLDERS,
        mentions_bot=own,
        mentions_other_user=other,
        sent_at=event.timestamp,
        **_reply_fields(raw, bot),
    )
