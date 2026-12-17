"""Offer a fitting meme to the model now and then."""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any

from ..config.content import load_yaml

_HEADER = (
    "Memes you know. Use one ONLY if it fits perfectly, paraphrase it, "
    "never explain the definition:"
)


class Memes:
    def __init__(self, roll: Callable[[], float] = random.random) -> None:
        raw = load_yaml("memes.yaml")
        self._memes: list[dict[str, Any]] = raw["memes"]
        self._probability = float(raw["probability"])
        self._gap = int(raw["min_messages_between"])
        self._menu = int(raw["offer_max"])
        self._roll = roll
        self._since: dict[int, int] = {}

    def offer(self, chat_id: int, text: str) -> str:
        """Memes named in the message, else sometimes a short random menu."""
        since = self._since.get(chat_id, self._gap) + 1
        self._since[chat_id] = since
        folded = text.casefold()
        named = [
            meme
            for meme in self._memes
            if any(str(word).casefold() in folded for word in meme["keywords"])
        ]
        if not named:
            if since <= self._gap or self._roll() > self._probability:
                return ""
            named = random.sample(self._memes, min(self._menu, len(self._memes)))
        self._since[chat_id] = 0
        lines = [
            f"- {meme['name']}: {meme['meaning']} (when: {meme['usage']})"
            for meme in named[: self._menu]
        ]
        return "\n".join([_HEADER, *lines])
