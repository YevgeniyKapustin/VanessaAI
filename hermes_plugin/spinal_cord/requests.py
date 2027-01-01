"""Which of her a request to the model gets, by where the request comes from."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..brain.prefrontal.character import Character
from .api_chat.rules import RULES
from .body import Place
from .platforms import API, SUBAGENT

type _Request = dict[str, Any]


class Requests:
    def __init__(self, character: Character, places: Mapping[str, Place]) -> None:
        self._character = character
        self._places = places

    def register(self, ctx: Any) -> None:
        ctx.register_middleware("llm_request", self.on_request)

    def on_request(
        self, request: _Request, platform: str = "", session_id: str = "", **_: Any
    ) -> _Request:
        """``llm_request`` middleware."""
        return {
            "request": self._hers(request, platform, session_id),
            "source": "vanessa",
        }

    def _hers(self, request: _Request, platform: str, session_id: str) -> _Request:
        place = self._places.get(platform)
        if place is not None:
            return self._character.in_talk(request, session_id, place)
        if platform == SUBAGENT:
            return self._character.of_helper(request)
        if platform == API:
            return self._character.by_rules(request, RULES)
        return self._character.alone(request)
