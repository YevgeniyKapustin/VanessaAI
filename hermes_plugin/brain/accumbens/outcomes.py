"""Better or worse than she expected: what comes back to her words.

It comes with the first short step on a message, as a feeling does. What she
expected of a message of her own she wrote down herself (`log.py`); of an answer in a
talk she judges by the talk.
"""

from __future__ import annotations

from datetime import tzinfo

from ...core.side_lines import take_line
from ...db import Database
from ...spinal_cord.signal import Signal
from ..hippocampus.traces import Traces, block

_WORD = "CAME OUT"


class Outcomes:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._traces = Traces(db, zone, "came_out")

    def take(self, message: Signal, answer: str) -> tuple[str, str]:
        """Keeps how it came out for her; the answer without that line."""
        rest, came = take_line(answer, _WORD)
        self._traces.leave(message, came)
        return rest, came

    def shown(self, chat_id: int) -> str:
        opening = "Against what you expected."
        return block("it_came_out", opening, self._traces.fresh(chat_id))

    def of_day(self, since: float) -> str:
        return block("came_out_today", "", self._traces.since(since))
