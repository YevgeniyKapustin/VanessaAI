"""Her quick look at a group message that is not addressed to her.

A full turn runs as an agent with tools answering a person, and in that frame
the model nearly always writes something. So a message nobody addressed to her
first gets a short call of her own model, with her persona and the chat log
but no tools: she decides to speak, react or let it pass. The full turn runs
only when she chose to speak.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from ..inbound import Inbound
from ..prompt import TurnContext, identity
from ..reply import REACTIONS

logger = logging.getLogger(__name__)

_TIMEOUT = 20.0
_PROMPT = Path(__file__).parent.parent / "prompt" / "look.md"


@dataclass(frozen=True, slots=True)
class Glance:
    speak: bool
    reason: str
    reaction: str | None = None


_PASS = Glance(speak=False, reason="look_pass")


@cache
def _rules() -> str:
    text = _PROMPT.read_text(encoding="utf-8").strip()
    return text.replace("{reactions}", " ".join(sorted(REACTIONS)))


def _glance(answer: str) -> Glance:
    words = answer.strip().strip("`").split()
    word = words[0].upper().strip(".:") if words else ""
    if word == "SPEAK":
        return Glance(speak=True, reason="look_speak")
    if word == "REACT" and len(words) > 1:
        emoji = words[1].replace("\ufe0f", "")
        if emoji in REACTIONS:
            return Glance(speak=False, reason="look_react", reaction=emoji)
    return _PASS


class Look:
    def __init__(self, llm: Any, context: TurnContext) -> None:
        self._llm = llm
        self._context = context

    async def glance(self, message: Inbound) -> Glance:
        """Any failure lets the message pass: silence is the safe side."""
        system = f"{identity('', chat=False)}\n\n{_rules()}"
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": self._context.build([message])},
        ]
        try:
            result = await self._llm.acomplete(
                messages, timeout=_TIMEOUT, purpose="look"
            )
        except Exception:
            logger.warning("look failed, letting the message pass", exc_info=True)
            return _PASS
        return _glance(result.text or "")
