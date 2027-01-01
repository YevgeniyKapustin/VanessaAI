"""Chats she reads only when somebody calls her there, picked by the owner.

After her own words she stays in the talk for a few messages more: people
answer her without a call. Her model does not see the other messages when
they come. They are in her journal all the same, so once called she reads
the talk around the call.
"""

from __future__ import annotations

import re
from fnmatch import fnmatchcase

from ..config.settings import settings
from ..hippocampus.journal import Journal
from ..spinal_cord.inbound import Inbound, addressed

_WORD = re.compile(r"\w+")
# How many messages after her last words she still looks at.
_AFTER_HER = 4


def is_passed_by(message: Inbound, journal: Journal) -> bool:
    """The message is in the journal already."""
    if message.chat_id not in settings.on_call_chats:
        return False
    return not (_calls(message) or _after_her(message.chat_id, journal))


def _after_her(chat_id: int, journal: Journal) -> bool:
    talk = journal.talk(chat_id, _AFTER_HER + 1)
    return any(said.role == "assistant" for said in talk)


def _calls(message: Inbound) -> bool:
    """A tag, an answer to her or her name anywhere in the text."""
    if addressed(message):
        return True
    masks = [mask.casefold() for mask in (settings.name, *settings.call_names)]
    words = _WORD.findall(message.text.casefold())
    return any(fnmatchcase(word, mask) for word in words for mask in masks)
