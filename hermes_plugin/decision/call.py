"""Chats she reads only when somebody calls her there, picked by the owner.

Her model does not see the other messages when they come. They are in her
journal all the same, so once called she reads the talk around the call.
"""

from __future__ import annotations

import re
from fnmatch import fnmatchcase

from ..config.settings import settings
from ..inbound import Inbound, addressed

_WORD = re.compile(r"\w+")


def is_passed_by(message: Inbound) -> bool:
    return message.chat_id in settings.on_call_chats and not _calls(message)


def _calls(message: Inbound) -> bool:
    """A tag, an answer to her or her name anywhere in the text."""
    if addressed(message):
        return True
    masks = [mask.casefold() for mask in (settings.name, *settings.call_names)]
    words = _WORD.findall(message.text.casefold())
    return any(fnmatchcase(word, mask) for word in words for mask in masks)
