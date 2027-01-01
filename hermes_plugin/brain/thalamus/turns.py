"""Turns in flight: ties a gateway event to the agent hooks of its run.

The agent hooks get a session id and the gateway's context variables, not the
signal. This registry keeps the signal, her body in that talk and the sender.
"""

from __future__ import annotations

import asyncio
import re
import sys
from collections import OrderedDict
from collections.abc import Container
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any

from gateway import session_context
from gateway.session_context import get_session_env

from ...spinal_cord.body import Body, VoiceNote
from ...spinal_cord.signal import Signal

_MAX_TURNS = 256
_MAX_SESSIONS = 2048
_SHELF = "vanessa_turns_by_body"
# Opens the message of a turn she started herself, see `prefrontal/onward.py`.
GO_ON = "[You go on with your work]"
# Hermes puts this above every message it hands over late.
_LATE_ID = re.compile(
    r'^Gateway message origin .*\n\{.*?"message_id": "(\d+)"', re.MULTILINE
)


@dataclass(slots=True)
class Turn:
    message: Signal
    body: Body
    loop: asyncio.AbstractEventLoop
    # What she recorded for this answer.
    aloud: list[VoiceNote] = field(default_factory=list)


type _Open = OrderedDict[tuple[int, int | None], Turn]
type _Senders = OrderedDict[str, int]


def _kept(profile: str) -> tuple[_Open, _Senders]:
    """The turns of this profile, also those opened before a plugin reload.

    Hermes loads every plugin anew when one is installed or updated, even while
    she is answering. The plugin's own modules are dropped then, this one is not.
    """
    shelf = sys.modules.setdefault(_SHELF, ModuleType(_SHELF))
    return vars(shelf).setdefault(profile, (OrderedDict(), OrderedDict()))


class Turns:
    def __init__(self, profile: str, channels: Container[str]) -> None:
        """``channels``: what Hermes calls the ways by which signals come here."""
        self._turns, self._senders = _kept(profile)
        self._channels = channels

    def open(self, turn: Turn) -> None:
        self._turns[(turn.message.chat_id, turn.message.message_id)] = turn
        while len(self._turns) > _MAX_TURNS:
            self._turns.popitem(last=False)

    def hears(self, platform: str) -> bool:
        """An agent hook speaks of a turn of hers that began with a signal.

        Not of a helper of hers: it works inside her turn, under a name of its own.
        """
        return platform in self._channels

    def of(self, platform: str) -> Turn | None:
        """The turn an agent hook speaks of."""
        return self.current() if self.hears(platform) else None

    def current(self) -> Turn | None:
        """The turn whose agent run is calling; the last one of several."""
        waiting = self.waiting()
        return waiting[-1] if waiting else None

    def message(self) -> Signal | None:
        """What the calling agent run answers."""
        turn = self.current()
        return turn.message if turn else None

    def waiting(self) -> list[Turn]:
        """The messages this run answers.

        What a person writes while she answers comes as one follow-up run. Its
        context still names the first message, only its event knows the others.
        """
        opener = self._opener()
        if opener is None:
            return []
        return self._late(opener, _running_event()) or [opener]

    def _late(self, opener: Turn, event: Any) -> list[Turn]:
        if event is None or event.internal:
            return []
        own_id = _number(event.message_id)
        ids = [own_id] if own_id else map(int, _LATE_ID.findall(event.text or ""))
        chat_id, sender_id = opener.message.chat_id, opener.message.sender_id
        found = [self._turns.get((chat_id, number)) for number in ids]
        late = [
            turn
            for turn in found
            if turn is not None
            and turn is not opener
            # Anybody can type such a header with the number of the owner's message.
            and (own_id or turn.message.sender_id == sender_id)
        ]
        for turn in late:
            turn.body.follow(opener.body)
        return late

    def _opener(self) -> Turn | None:
        """The turn named by the gateway's context."""
        if not self._heard_here():
            return None
        chat_id = _number(get_session_env("HERMES_SESSION_CHAT_ID"))
        if not chat_id:
            return None
        message_id = _number(get_session_env("HERMES_SESSION_MESSAGE_ID"))
        if message_id is not None:
            return self._turns.get((chat_id, message_id))
        return self._turns.get((chat_id, _started_by())) or self._last(
            chat_id, _number(get_session_env("HERMES_SESSION_USER_ID"))
        )

    def _last(self, chat_id: int, user_id: int | None) -> Turn | None:
        """Hermes does not know what started this work: it was not a message."""
        return next(
            (
                turn
                for turn in reversed(self._turns.values())
                if turn.message.chat_id == chat_id
                and user_id in (None, turn.message.sender_id)
            ),
            None,
        )

    def bind_sender(self, session_id: str, sender_id: str) -> None:
        self._senders[session_id] = _number(sender_id) or 0
        self._senders.move_to_end(session_id)
        while len(self._senders) > _MAX_SESSIONS:
            self._senders.popitem(last=False)

    def sender(self, session_id: str) -> int | None:
        """Who writes in this session; None when no signal began it.

        0 means "somebody, unknown who": the policy treats it as a guest.
        """
        if session_id in self._senders:
            return self._senders[session_id]
        if not self._heard_here():
            return None
        return _number(get_session_env("HERMES_SESSION_USER_ID")) or 0

    def _heard_here(self) -> bool:
        return self.hears(get_session_env("HERMES_SESSION_PLATFORM") or "")


def _running_event() -> Any:
    bound = getattr(session_context, "_SESSION_TURN_EVENT", None)
    return bound.get() if bound is not None else None


def _started_by() -> int | None:
    """The message whose background work reports back in this turn.

    By now somebody may have written more: that is not what the work was for.
    """
    metadata = getattr(_running_event(), "metadata", None) or {}
    return _number(metadata.get("original_trigger_message_id"))


def nobody_wrote() -> bool:
    """The turn was started by Hermes or by herself, not by a message."""
    return bool(getattr(_running_event(), "internal", False))


def going_on() -> str:
    """What she started this turn with, to finish her work; empty in any other."""
    text = (_running_event().text or "") if nobody_wrote() else ""
    return text if GO_ON in text else ""


def is_background_result() -> bool:
    """Work she handed over reports back; nobody wrote to her."""
    return nobody_wrote() and not going_on()


def _number(value: str | None) -> int | None:
    text = (value or "").strip()
    return int(text) if text.lstrip("-").isdigit() else None
