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
# She is in the middle of a long turn: the chat waits for its end otherwise.
_BUSY = (
    "\n\nYou are busy with <your_work>; it reaches the chat only when done. "
    "Your decision about <current_message>: PASS, REACT <emoji>, "
    "SPEAK to take it into the work, or SAY <a short line to write in the chat now>; "
    "for SAY write the line alone, without a reason."
)


@dataclass(frozen=True, slots=True)
class Glance:
    speak: bool
    reason: str
    reaction: str | None = None
    # A short line she writes at once while her long turn goes on.
    line: str | None = None


_PASS = Glance(speak=False, reason="look_pass")


@cache
def _rules() -> str:
    text = _PROMPT.read_text(encoding="utf-8").strip()
    return text.replace("{reactions}", " ".join(sorted(REACTIONS)))


def _glance(answer: str, *, busy: bool = False) -> Glance:
    words = answer.strip().replace("`", "").split()
    return _busy(words) if busy else _calm(words)


def _head(words: list[str]) -> str:
    return words[0].upper().strip(".:—-") if words else ""


def _busy(words: list[str]) -> Glance:
    """In the middle of her work anything but a decision is a line to say."""
    word = _head(words)
    if word in ("SPEAK", "REACT", "PASS"):
        return _calm(words)
    return _said(" ".join(words[1:] if word == "SAY" else words))


def _calm(words: list[str]) -> Glance:
    word = _head(words)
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


def _said(line: str) -> Glance:
    line = line.strip(' "«»—-')
    if not line:
        return _PASS
    return Glance(speak=True, reason="look_said", line=line)


class Look:
    def __init__(self, llm: Any, context: TurnContext) -> None:
        self._llm = llm
        self._context = context

    async def glance(self, message: Inbound, work: str | None = None) -> Glance:
        """Any failure lets the message pass: silence is the safe side."""
        system = f"{identity('', chat=False)}\n\n{_rules()}"
        content = self._context.build([message])
        if work:
            content += f"\n\n<your_work>\n{work}\n</your_work>{_BUSY}"
        else:
            content += _ASK
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": content},
        ]
        try:
            result = await self._llm.acomplete(
                messages, timeout=_TIMEOUT, purpose="look"
            )
        except Exception:
            logger.warning("look failed, letting the message pass", exc_info=True)
            return _PASS
        answer = (result.text or "").strip()
        glance = _glance(answer, busy=bool(work))
        logger.info("look %s: %s", message.message_id, answer[:160])
        return glance
