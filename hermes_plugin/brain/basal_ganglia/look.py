"""Her quick look at a group message.

A full turn runs as an agent with tools answering a person, and in that frame
the model nearly always writes something. So every group message, a tag of her
too, first gets a short call of her own model, with her persona and the chat
log but no tools: she decides to speak, react or let it pass. The full turn
runs only when she chose to speak. What the message stirs in her comes with the same
step, so her turn begins with it.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from functools import cache
from html import escape
from pathlib import Path
from typing import Any

from ...spinal_cord.body import Place
from ...spinal_cord.signal import Signal, answers_other
from ..brainstem.alarm import Alarm
from ..cortex.context import TurnContext
from ..cortex.inside import Inside
from ..prefrontal.identity import identity

logger = logging.getLogger(__name__)

_TIMEOUT = 20.0
_PROMPT = Path(__file__).with_name("look.md")
# Last in the message: with the request far above, the model answers the
# message itself instead of deciding.
_ASK = (
    "\n\nYour decision about <current_message>: PASS, REACT <emoji>, SPEAK or "
    "SAY <line>. With SPEAK or SAY, REMINDS: <words> on a line of its own."
)
# The model takes any "you" as itself, whoever is quoted above. Measured: only the
# name here together with the same name in `to` helps, and quotes around it spoil it.
_TO_OTHER = (
    '\n\n<current_message> is written to {other}: "you" in it is {other}, '
    "unless it calls you by name."
)
# In the middle of a long turn the look does not know what her work has come to, and
# a line of its own was made up one time in three. The turn itself answers.
_BUSY = (
    "\n\nYou are busy with <your_work>. Your decision about <current_message>: "
    "PASS, REACT <emoji>, or SPEAK: you answer it from the work, while it goes on."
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
    # A short line she writes at once, before her turn.
    line: str | None = None


_PASS = Glance(speak=False, reason="look_pass")
# Not her choice: the model did not answer.
_FAILED = Glance(speak=False, reason="look_failed")


@cache
def _rules(reactions: tuple[str, ...]) -> str:
    text = _PROMPT.read_text(encoding="utf-8").strip()
    return text.replace("{reactions}", " ".join(sorted(reactions)))


def _to_whom(message: Signal) -> str:
    """Says who "you" is when the message answers somebody else."""
    other = answers_other(message)
    return _TO_OTHER.format(other=escape(other)) if other else ""


def _glance(answer: str, place: Place, *, busy: bool = False) -> Glance:
    answer = answer.replace("`", "").strip()
    found = _DECISION.match(answer)
    word, rest = (found[1].upper(), found[2]) if found else ("", answer)
    if word == "SAY" and not busy:
        return _said(rest)
    if word == "SAY" or (answer and not word):
        # She wrote the reply itself instead of a decision: she wants to speak.
        return Glance(speak=True, reason="look_wrote")
    return _decided(word, rest, place)


def _decided(word: str, rest: str, place: Place) -> Glance:
    if word == "SPEAK":
        return Glance(speak=True, reason="look_speak")
    if word == "REACT":
        return _reaction(rest.split(), place)
    return _PASS


def _reaction(words: list[str], place: Place) -> Glance:
    emoji = words[0].replace("\ufe0f", "") if words else ""
    if emoji in place.reactions:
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
    def __init__(
        self, llm: Any, context: TurnContext, inside: Inside, alarm: Alarm
    ) -> None:
        self._llm = llm
        self._context = context
        self._inside = inside
        self._alarm = alarm

    async def glance(self, message: Signal, work: str | None = None) -> Glance:
        """Any failure lets the message pass: silence is the safe side."""
        system = f"{identity()}\n\n{_rules(message.place.reactions)}"
        content = self._context.glance(message)
        if draws := self._inside.draws([message], self._inside.tone()):
            content += f"\n{draws}"
        content += _to_whom(message)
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
        answer, stirred = self._inside.stir(message, (result.text or "").strip())
        glance = _glance(answer, message.place, busy=bool(work))
        logger.info("look %s: %s / %s", message.message_id, answer[:160], stirred)
        return glance
