"""Proxy mode: in the agents' chat Vanessa answers bots for the owner."""

from __future__ import annotations

import re

from ..config.settings import settings
from ..spinal_cord.inbound import Inbound


def _names_owner(text: str) -> bool:
    folded = text.casefold()
    return any(
        re.search(rf"(?<![\w@])@?{re.escape(name.casefold())}(?!\w)", folded)
        for name in settings.owner_names
    )


def is_proxy_question(message: Inbound) -> bool:
    """Another agent turns to the owner in a proxy chat; she judges whether it asks."""
    return (
        message.sender_is_bot
        and message.chat_id in settings.proxy_chat_ids
        and (
            message.reply_to_sender_id in settings.owner_ids
            or _names_owner(message.text)
        )
    )
