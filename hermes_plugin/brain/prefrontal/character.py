"""Who she is, at the head of the system prompt, wherever she is asked."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ...access.policy import full_access, hide_tools
from ...spinal_cord.body import Place
from ..motor_cortex.abilities import told
from ..motor_cortex.stickers import Stickers
from ..motor_cortex.tool_schemas import everywhere, manual
from ..thalamus.turns import Turns
from .identity import TALK, VOICE, apply_identity, identity, with_rules, without_intro

type _Request = dict[str, Any]


class Character:
    def __init__(
        self, turns: Turns, stickers: Stickers, tools: str, work_rules: str
    ) -> None:
        """``tools``: all her own ones as text."""
        self._turns = turns
        self._stickers = stickers
        self._tools = tools
        self._work_rules = work_rules

    def in_talk(self, request: _Request, session_id: str, place: Place) -> _Request:
        """Her whole brain hears this talk; her body there can do what ``place`` says."""
        work = self._work_rules if full_access(self._turns.sender(session_id)) else ""
        block = identity(
            TALK,
            without=VOICE,
            abilities=told(place, self._stickers.tags()),
            manual=self._tools,
            work_rules=work,
        )
        request = without_intro(apply_identity(request, block))
        return hide_tools(self._turns, session_id, request)

    def by_rules(self, request: _Request, rules: Path) -> _Request:
        """Where she only answers, by rules of that place."""
        block = identity(
            rules, manual=manual(everywhere()), work_rules=self._work_rules
        )
        return apply_identity(request, block)

    def of_helper(self, request: _Request) -> _Request:
        """It works for her and reports to her: the rules, not the character."""
        return with_rules(request, self._work_rules)

    def alone(self, request: _Request) -> _Request:
        """Nobody is there: a thought of her own, her sleep, a task."""
        return apply_identity(request, identity())
