"""What she takes in of a message that got to her, in the order the chat wrote.

A voice message is listened to and a photo looked at before anything stirs in her.
"""

from __future__ import annotations

import asyncio

from ...spinal_cord.marks import PHOTO
from ...spinal_cord.signal import Signal
from ..hippocampus.journal import Journal
from ..occipital.glimpse import glimpse
from ..occipital.photos import Album
from ..temporal.hearing import heard, with_said, within


class Senses:
    def __init__(self, journal: Journal, album: Album | None) -> None:
        self._journal = journal
        self._album = album
        self._chats: dict[int, asyncio.Lock] = {}

    def turn(self, chat_id: int) -> asyncio.Lock:
        """One message of a chat at a time, first come first."""
        return self._chats.setdefault(chat_id, asyncio.Lock())

    async def take_in(self, message: Signal) -> Signal:
        """The message with what was said or shown, in her journal too."""
        taken = await self._seen(await heard(message))
        if taken is not message:
            self._journal.edit(taken)
        return taken

    async def _seen(self, message: Signal) -> Signal:
        if not message.shows or self._album is None:
            return message
        return with_said(message, PHOTO, await within(glimpse(self._album, message)))
