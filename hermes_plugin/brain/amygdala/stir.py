"""The first moment of a private message: what it stirs, before she thinks.

In a group her quick look brings it together with the decision. In private there is
nothing to decide, every message goes to her turn, so here only this is asked.
"""

from __future__ import annotations

import logging
from functools import cache
from pathlib import Path
from typing import Any

from ...spinal_cord.signal import Signal
from ..cortex.context import TurnContext
from ..cortex.inside import Inside
from ..prefrontal.identity import identity

logger = logging.getLogger(__name__)

# Her turn waits for it.
_TIMEOUT = 10.0
_PROMPT = Path(__file__).with_name("stir.md")
_ASK = (
    "\n\nYour three lines about <current_message>: FELT: <what>, <good or bad>, "
    "<how strongly, 1 to 5>, then CAME OUT: <how>, <good or bad>, <how strongly, "
    "1 to 5>, then REMINDS: <what>. SLIPPED: <what>, <how strongly> only if you did."
)


@cache
def _rules() -> str:
    return _PROMPT.read_text(encoding="utf-8").strip()


class Stir:
    def __init__(self, llm: Any, context: TurnContext, inside: Inside) -> None:
        self._llm = llm
        self._context = context
        self._inside = inside

    async def at(self, message: Signal) -> None:
        """Any failure leaves her calm, the answer does not hang on it."""
        messages = [
            {"role": "system", "content": f"{identity()}\n\n{_rules()}"},
            {"role": "user", "content": self._context.glance(message) + _ASK},
        ]
        try:
            result = await self._llm.acomplete(
                messages, timeout=_TIMEOUT, purpose="stir"
            )
        except Exception:
            logger.warning("nothing stirred: the model did not answer", exc_info=True)
            return
        _, stirred = self._inside.stir(message, (result.text or "").strip())
        logger.info("stir %s: %s", message.message_id, stirred)
