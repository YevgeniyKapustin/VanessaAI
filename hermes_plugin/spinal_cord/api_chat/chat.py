"""Her chat in an app that reaches Hermes over HTTP: no bot, no Telegram.

Hermes keeps the talk there, hands every message to her and streams her answer
as she writes it. So there is no gate, no quick look and no clean-up of what
she says: the turn gets what is on her mind besides this talk, and her journal
keeps what was said, for her other chats, her nights and her free time.
"""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

from gateway.session_context import get_session_env

from ...brain.brainstem.heart import Heart
from ...brain.cerebellum.review import in_review
from ...shared import Shared
from ..platforms import API
from ..signal import Signal
from .ids import Ids
from .message import read

_MAX_CHATS = 256


class ApiChat:
    def __init__(self, ids: Ids, shared: Shared, heart: Heart) -> None:
        self._ids = ids
        self._journal = shared.journal
        self._archive = shared.archive
        self._context = shared.context
        self._heart = heart
        # session: the message her turn there answers
        self._asked: OrderedDict[str, Signal] = OrderedDict()

    def register(self, ctx: Any) -> None:
        ctx.register_hook("pre_llm_call", self.on_turn_start)
        ctx.register_hook("post_llm_call", self.on_turn_end)
        ctx.register_platform_handler(API, self._on_open)

    def _on_open(self, _app: Any, _adapter: Any) -> None:
        """Runs on the gateway loop when Hermes opens its API."""
        self._heart.start()

    def current(self) -> Signal | None:
        """The message the calling turn answers."""
        return self._asked.get(_session())

    def on_turn_start(
        self,
        session_id: str = "",
        platform: str = "",
        user_message: Any = None,
        **_: Any,
    ) -> dict | None:
        """``pre_llm_call``: her mind, the people, her other chats."""
        if platform != API or in_review():
            return None
        self._heart.wake()
        session = _session() or session_id
        message = read(self._ids, session, user_message)
        self._keep(session, message)
        return {"context": self._context.beside(message)}

    def _keep(self, session: str, message: Signal) -> None:
        self._journal.add_user(message)
        if self._archive.person(message.sender_id) is None:
            self._archive.meet(message.sender_id, message.sender_name)
        self._asked[session] = message
        self._asked.move_to_end(session)
        while len(self._asked) > _MAX_CHATS:
            self._asked.popitem(last=False)

    def on_turn_end(
        self,
        session_id: str = "",
        platform: str = "",
        assistant_response: str = "",
        **_: Any,
    ) -> None:
        """``post_llm_call``: what she answered."""
        text = (assistant_response or "").strip()
        if platform == API and text and not in_review():
            self._journal.add_own(self._ids.chat(_session() or session_id), text)


def _session() -> str:
    """The id the app knows: Hermes gives a long talk a new one when it shortens it."""
    if get_session_env("HERMES_SESSION_PLATFORM") != API:
        return ""
    return get_session_env("HERMES_SESSION_CHAT_ID") or ""
