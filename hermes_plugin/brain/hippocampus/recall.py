"""What a message brings back to her: people, notes and old talk.

A person does not look memories up, they come by what is said. Here they come by
the words of the messages and by her own words for what these remind her of.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import tzinfo
from functools import partial

from ...config.settings import settings
from ...core.messages import ContextMessage
from ...db import Database
from ...spinal_cord.signal import Signal
from ..temporal.elsewhere import opening, recent_talks
from ..temporal.lines import line
from ..temporal.people import Archive
from .cues import cues
from .days import Days
from .journal import Journal
from .moments import moments
from .old_talk import Held, Place, places
from .people_recall import known

logger = logging.getLogger(__name__)

_OPENING = "This comes back to you from before."
# Of the whole block and of one old message in it.
_ROOM, _MESSAGE = 3000, 250


@dataclass(frozen=True, slots=True)
class Recall:
    db: Database
    journal: Journal
    archive: Archive
    zone: tzinfo
    days: Days

    def blocks(
        self,
        messages: Sequence[Signal],
        log: list[ContextMessage],
        hers: str,
        *,
        turn: bool = False,
    ) -> tuple[str, ...]:
        """``hers``: her words for what the messages remind her of.

        ``turn``: her full turn, where what comes to mind grows stronger.
        """
        if not settings.memory:
            return ()
        return (
            _safely(partial(self._known, turn=turn), messages, log, hers),
            _safely(self._older, messages, log, hers),
        )

    def _known(
        self,
        messages: Sequence[Signal],
        log: list[ContextMessage],
        hers: str,
        *,
        turn: bool,
    ) -> str:
        groups = self.journal.groups()
        return known(self.archive, groups, messages, log, hers, turn=turn)

    def _older(
        self, messages: Sequence[Signal], log: list[ContextMessage], hers: str
    ) -> str:
        """Old days, moments and old talk come by her words alone."""
        wanted = cues("", hers)
        if not wanted:
            return ""
        days = _safely(self.days.reminded, wanted)
        held = self._held(messages, log)
        only = None if settings.other_chats else held.here
        found = places(self.db, wanted, held, only)
        felt = _safely(moments, self.db, wanted, messages, self.zone)
        places_ = (self._place(place, held.here) for place in found)
        return _block([days, *felt, *places_])

    def _held(self, messages: Sequence[Signal], log: list[ContextMessage]) -> Held:
        here = messages[-1].chat_id
        talks = [(here, log)]
        if settings.other_chats:
            writer = messages[-1].sender_id
            talks += recent_talks(self.db, self.journal, here, writer)
        shown = {(chat, item.created_at) for chat, talk in talks for item in talk}
        return Held(here, {item.message_id for item in messages}, shown)

    def _place(self, place: Place, here: int) -> str:
        chat_id, talk = place
        head = (
            '<chat type="this">'
            if chat_id == here
            else opening(chat_id, self.journal.groups(), talk)
        )
        lines = [
            line(
                replace(item, content=item.content[:_MESSAGE], reply_to_text=None),
                self.zone,
            )
            for item in talk
        ]
        return "\n".join((head, *lines, "</chat>"))


def _safely(part: Callable[..., str], *args: object) -> str:
    """A memory that does not come must not take the rest of her turn with it."""
    try:
        return part(*args)
    except Exception:
        logger.exception("nothing came back to her")
        return ""


def _block(places_: list[str]) -> str:
    """The places that fit, the best first."""
    taken: list[str] = []
    room = _ROOM
    for place in places_:
        if place and len(place) < room:
            room -= len(place) + 1
            taken.append(place)
    if not taken:
        return ""
    return "\n".join(("<you_recall>", _OPENING, *taken, "</you_recall>"))
