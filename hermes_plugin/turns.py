"""Turns in flight: ties a gateway event to the agent hooks of its run.

The agent hooks get a session id and the gateway's context variables, not the
event. This registry keeps the event, the live adapter and the sender.
"""

from __future__ import annotations

import asyncio
import sys
from collections import OrderedDict
from dataclasses import dataclass
from types import ModuleType
from typing import Any

from gateway.session_context import get_session_env

from .inbound import Inbound

_MAX_TURNS = 256
_MAX_SESSIONS = 2048
_SHELF = "vanessa_turns"
TELEGRAM = "telegram"
SUBAGENT = "subagent"


@dataclass(slots=True)
class Turn:
    message: Inbound
    event: Any
    adapter: Any
    loop: asyncio.AbstractEventLoop
    # She said «гляну» already.
    acked: bool = False
    # Answered already: what comes next is the result of background work.
    done: bool = False
    # Her reaction is on this message; Telegram keeps only one.
    reacted: bool = False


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
    def __init__(self, profile: str) -> None:
        self._turns, self._senders = _kept(profile)

    def open(self, turn: Turn) -> None:
        self._turns[(turn.message.chat_id, turn.message.message_id)] = turn
        while len(self._turns) > _MAX_TURNS:
            self._turns.popitem(last=False)

    def current(self) -> Turn | None:
        """The turn whose agent run is calling, from the gateway's context."""
        if get_session_env("HERMES_SESSION_PLATFORM") != TELEGRAM:
            return None
        chat_id = _number(get_session_env("HERMES_SESSION_CHAT_ID"))
        if not chat_id:
            return None
        message_id = _number(get_session_env("HERMES_SESSION_MESSAGE_ID"))
        if message_id is not None:
            return self._turns.get((chat_id, message_id))
        return self._last(chat_id, _number(get_session_env("HERMES_SESSION_USER_ID")))

    def _last(self, chat_id: int, user_id: int | None) -> Turn | None:
        """Background work reports back without the message that started it."""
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
        """Telegram sender of this session; None when it is not a Telegram one.

        0 means "Telegram, sender unknown": the policy treats it as a guest.
        """
        if session_id in self._senders:
            return self._senders[session_id]
        if get_session_env("HERMES_SESSION_PLATFORM") != TELEGRAM:
            return None
        return _number(get_session_env("HERMES_SESSION_USER_ID")) or 0


def _number(value: str) -> int | None:
    text = (value or "").strip()
    return int(text) if text.lstrip("-").isdigit() else None
