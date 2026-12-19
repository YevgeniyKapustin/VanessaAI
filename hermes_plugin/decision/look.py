"""Her quick look at a group message.

A full turn runs as an agent with tools answering a person, and in that frame
the model nearly always writes something. So every group message, a tag of her
too, first gets a short call of her own model, with her persona and the chat
log but no tools: she decides to speak, react or let it pass. The full turn
runs only when she chose to speak.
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
# Last in the message: with the request far above, the model answers the
# message itself instead of deciding.
_ASK = "\n\nYour decision about <current_message>: PASS, REACT <emoji> or SPEAK."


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
    words = answer.strip().replace("`", "").split()
    word = words[0].upper().strip(".:—-") if words else ""
    if word == "SPEAK":
        return Glance(speak=True, reason="look_speak")
    if word == "REACT":
        return _reaction(words[1:])
    if word == "PASS" or not words:
        return _PASS
    # She wrote the reply itself instead of a decision: she wants to speak.
    return Glance(speak=True, reason="look_wrote")


def _reaction(words: list[str]) -> Glance:
    emoji = words[0].replace("\ufe0f", "") if words else ""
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
            {"role": "user", "content": self._context.build([message]) + _ASK},
        ]
        try:
            result = await self._llm.acomplete(
                messages, timeout=_TIMEOUT, purpose="look"
            )
        except Exception:
            logger.warning("look failed, letting the message pass", exc_info=True)
            return _PASS
        answer = (result.text or "").strip()
        glance = _glance(answer)
        logger.info("look %s: %s", message.message_id, answer[:160])
        return glance
