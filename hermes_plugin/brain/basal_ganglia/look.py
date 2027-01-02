"""Her quick look at a group message.

A full turn runs as an agent with tools answering a person, and in that frame
the model nearly always writes something. So every group message, a tag of her
too, first gets a short call of her own model, with her persona and the chat
log but no tools: she decides to speak, react or let it pass. The full turn
runs only when she chose to speak. What the message stirs in her comes with the same
step, so her turn begins with it.

Where people hear each other nobody waits for a turn: there the look is the answer
itself, and her turn comes after it only when she needs more. When nobody speaks there,
something may come to her by itself, by the same way.
"""

from __future__ import annotations

import logging
from functools import cache
from html import escape
from pathlib import Path
from typing import Any

from ...spinal_cord.body import Place
from ...spinal_cord.reach import is_heard
from ...spinal_cord.signal import Signal, answers_other
from ..amygdala.face import asked
from ..brainstem.alarm import Alarm
from ..brainstem.standstill import Standstill
from ..broca.talking import Talking
from ..cortex.context import TurnContext
from ..cortex.inside import Inside
from ..motor_cortex.move_words import known
from ..prefrontal.identity import identity
from .glance import FAILED, Glance, spoken, written

logger = logging.getLogger(__name__)

_TIMEOUT = 20.0
_WRITTEN, _LIVE, _QUIET, _STIRS, _ALOUD = (
    Path(__file__).parent / name
    for name in ("look.md", "live.md", "quiet.md", "stirs.md", "../broca/aloud.md")
)
# Last in the message: with the request far above, the model answers the
# message itself instead of deciding.
_ASK = (
    "\n\nYour decision about <current_message>: PASS, REACT <emoji>, SPEAK or "
    "SAY <line>. With SPEAK or SAY, REMINDS: <words> on a line of its own."
)
_ASK_LIVE = (
    "\n\nYour decision about <current_message>: PASS or SAY <words>, and on lines of "
    "their own MORE and DO <move> when there is a need."
)
_ASK_QUIET = (
    "\n\n{why} Your decision: PASS or SAY <words>, and DO <move> on a line of its own."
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
# Hermes has lost a turn of hers there and does none till her owner lets go of it.
_STANDS = (
    "\n\nYour work in this chat stands till your owner sets it going: what you "
    "promise here now waits with the rest."
)


@cache
def _rules(place: Place, what: Path) -> str:
    rules, stirs, aloud = (
        path.read_text(encoding="utf-8").strip() for path in (what, _STIRS, _ALOUD)
    )
    for name, text in (
        ("stirs", stirs),
        ("face", asked(place.faces)),
        ("aloud", aloud),
        ("moves", known(place)),
        ("reactions", " ".join(sorted(place.reactions))),
    ):
        rules = rules.replace(f"{{{name}}}", text)
    return rules


def _read(answer: str, message: Signal, *, live: bool, busy: bool) -> Glance:
    if live and not busy:
        return spoken(answer)
    return written(answer, message.place, busy=busy)


def _to_whom(message: Signal) -> str:
    """Says who "you" is when the message answers somebody else."""
    other = answers_other(message)
    return _TO_OTHER.format(other=escape(other)) if other else ""


class Look:
    def __init__(
        self,
        llm: Any,
        context: TurnContext,
        inside: Inside,
        alarm: Alarm,
        standstill: Standstill,
    ) -> None:
        self._llm = llm
        self._context = context
        self._inside = inside
        self._alarm = alarm
        self._standstill = standstill

    async def glance(
        self,
        message: Signal,
        work: str | None = None,
        talking: Talking | None = None,
    ) -> Glance:
        """Any failure lets the message pass: silence is the safe side.

        ``talking``: where she is heard, her words are said while she looks.
        """
        live = is_heard(message.chat_id)
        content = self._context.glance(message)
        if draws := self._inside.draws([message], self._inside.tone()):
            content += f"\n{draws}"
        content += _to_whom(message)
        if work:
            content += f"\n\n<your_work>\n{work}\n</your_work>{_BUSY}"
        else:
            content += _STANDS if self._standstill.at(message.chat_id) else ""
            content += _ASK_LIVE if live else _ASK
        rules = _LIVE if live else _WRITTEN
        answer = await self._decided(message, rules, content, talking)
        if answer is None:
            return FAILED
        return _read(answer, message, live=live, busy=bool(work))

    async def quiet(self, here: Signal, why: str, talking: Talking | None) -> Glance:
        """Nobody speaks where she is with somebody: what comes to her then."""
        content = self._context.glance(here) + _ASK_QUIET.format(why=why)
        answer = await self._decided(here, _QUIET, content, talking)
        return FAILED if answer is None else spoken(answer)

    async def _decided(
        self, message: Signal, rules: Path, content: str, talking: Talking | None
    ) -> str | None:
        system = f"{identity()}\n\n{_rules(message.place, rules)}"
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": content},
        ]
        try:
            text = await self._answer(messages, talking)
        except Exception as error:
            logger.warning("look failed, letting the message pass", exc_info=True)
            await self._alarm.failed(error)
            return None
        self._alarm.worked()
        answer, stirred = self._inside.stir(message, text.strip())
        logger.info("look %s: %s / %s", message.message_id, answer[:160], stirred)
        return answer

    async def _answer(
        self, messages: list[dict[str, str]], talking: Talking | None
    ) -> str:
        if talking is not None:
            return await talking.answer(messages, _TIMEOUT)
        result = await self._llm.acomplete(messages, timeout=_TIMEOUT, purpose="look")
        return result.text or ""
