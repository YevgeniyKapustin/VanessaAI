"""Her quick look at a group message.

A full turn runs as an agent with tools answering a person, and in that frame
the model nearly always writes something. So every group message, a tag of her
too, first gets a short call of her own model, with her persona and the chat
log but no tools: she decides to speak, react or let it pass. The full turn
runs only when she chose to speak.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from functools import cache
from html import escape
from pathlib import Path
from typing import Any

from ..inbound import Inbound, answers_other
from ..prompt import TurnContext, identity
from ..reply import REACTIONS
from .alarm import Alarm

logger = logging.getLogger(__name__)

_TIMEOUT = 20.0
_PROMPT = Path(__file__).parent.parent / "prompt" / "look.md"
# Last in the message: with the request far above, the model answers the
# message itself instead of deciding.
_ASK = (
    "\n\nYour decision about <current_message>: PASS, REACT <emoji>, SPEAK or "
    "SAY <line>."
)
# The model takes any "you" as itself, whoever is quoted above. Measured: only the
# name here together with the same name in `to` helps, and quotes around it spoil it.
_TO_OTHER = (
    '\n\n<current_message> is written to {other}: "you" in it is {other}, '
    "unless it calls you by name."
)
# She is in the middle of a long turn: the chat waits for its end otherwise.
_BUSY = (
    "\n\nYou are busy with <your_work>; it reaches the chat only when done. "
    "Your decision about <current_message>: PASS, REACT <emoji>, "
    "SPEAK to take it into the work, or SAY <a short line to write in the chat now>; "
    "for SAY write the line alone, without a reason."
)


# The model puts any sign after the word, and a decision not recognised here
# would go to the chat as her line.
_DECISION = re.compile(
    r"\W*(PASS|REACT|SPEAK|SAY)\b[\s.,:;!*—–-]*(.*)", re.IGNORECASE | re.DOTALL
)


@dataclass(frozen=True, slots=True)
class Glance:
    speak: bool
    reason: str
    reaction: str | None = None
    # A short line she writes at once, before her turn or while it goes on.
    line: str | None = None


_PASS = Glance(speak=False, reason="look_pass")
# Not her choice: the model did not answer.
_FAILED = Glance(speak=False, reason="look_failed")


@cache
def _rules() -> str:
    text = _PROMPT.read_text(encoding="utf-8").strip()
    return text.replace("{reactions}", " ".join(sorted(REACTIONS)))


def _to_whom(message: Inbound) -> str:
    """Says who "you" is when the message answers somebody else."""
    other = answers_other(message)
    return _TO_OTHER.format(other=escape(other)) if other else ""


def _glance(answer: str, *, busy: bool = False) -> Glance:
    answer = answer.replace("`", "").strip()
    found = _DECISION.match(answer)
    word, rest = (found[1].upper(), found[2]) if found else ("", answer)
    if word == "SAY":
        return _said(rest)
    if answer and not word:
        return _wrote(rest, busy=busy)
    return _decided(word, rest)


def _decided(word: str, rest: str) -> Glance:
    if word == "SPEAK":
        return Glance(speak=True, reason="look_speak")
    if word == "REACT":
        return _reaction(rest.split())
    return _PASS


def _wrote(line: str, *, busy: bool) -> Glance:
    """In the middle of her work anything but a decision is a line to say."""
    if busy:
        return _said(line)
    # She wrote the reply itself instead of a decision: she wants to speak.
    return Glance(speak=True, reason="look_wrote")


def _reaction(words: list[str]) -> Glance:
    emoji = words[0].replace("\ufe0f", "") if words else ""
    if emoji in REACTIONS:
        return Glance(speak=False, reason="look_react", reaction=emoji)
    return _PASS


def _said(line: str) -> Glance:
    """Extra spaces go, her line breaks stay."""
    parts = [" ".join(part.split()) for part in line.splitlines()]
    line = "\n".join(filter(None, parts)).strip(' "«»—-')
    if not line:
        return _PASS
    return Glance(speak=True, reason="look_said", line=line)


class Look:
    def __init__(self, llm: Any, context: TurnContext, alarm: Alarm) -> None:
        self._llm = llm
        self._context = context
        self._alarm = alarm

    async def glance(self, message: Inbound, work: str | None = None) -> Glance:
        """Any failure lets the message pass: silence is the safe side."""
        system = f"{identity('', chat=False)}\n\n{_rules()}"
        content = self._context.glance(message) + _to_whom(message)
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
        except Exception as error:
            logger.warning("look failed, letting the message pass", exc_info=True)
            await self._alarm.failed(error)
            return _FAILED
        self._alarm.worked()
        answer = (result.text or "").strip()
        glance = _glance(answer, busy=bool(work))
        logger.info("look %s: %s", message.message_id, answer[:160])
        return glance
