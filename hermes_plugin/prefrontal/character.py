"""Who she is, at the head of the system prompt, wherever she is asked."""

from __future__ import annotations

from typing import Any

from ..access.policy import full_access, hide_tools
from ..motor_cortex.stickers import Stickers
from ..motor_cortex.tool_schemas import everywhere, manual
from ..spinal_cord.platforms import API, SUBAGENT, TELEGRAM
from ..thalamus.turns import Turns
from . import identity
from .identity import apply_identity, with_rules, without_intro

type _Request = dict[str, Any]


class Character:
    def __init__(
        self, turns: Turns, stickers: Stickers, tools: str, work_rules: str
    ) -> None:
        """``tools``: her own ones as text, for a chat with a bot."""
        self._turns = turns
        self._stickers = stickers
        self._tools = tools
        self._work_rules = work_rules

    def register(self, ctx: Any) -> None:
        ctx.register_middleware("llm_request", self.on_request)

    def on_request(
        self, request: _Request, platform: str = "", session_id: str = "", **_: Any
    ) -> _Request:
        """``llm_request`` middleware."""
        if platform == SUBAGENT:
            # It works for her and reports to her: the rules, not the character.
            request = with_rules(request, self._work_rules)
        elif platform == TELEGRAM:
            request = self._in_telegram(request, session_id)
        elif platform == API:
            block = identity("api", manual=manual(everywhere()), work=self._work_rules)
            request = apply_identity(request, block)
        else:
            request = apply_identity(request, identity())
        return {"request": request, "source": "vanessa"}

    def _in_telegram(self, request: _Request, session_id: str) -> _Request:
        work = self._work_rules if full_access(self._turns.sender(session_id)) else ""
        tags = self._stickers.tags()
        block = identity("chat", sticker_tags=tags, manual=self._tools, work=work)
        request = without_intro(apply_identity(request, block))
        return hide_tools(self._turns, session_id, request)
