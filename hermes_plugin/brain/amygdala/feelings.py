"""What stirs in her by itself and fades by itself.

She does not decide to feel. It comes with the first short step on a message, before
any thought: her quick look in a group, `stir.py` in private. It colours her next
talks for some hours, and in the night she sees what stirred during the day.
"""

from __future__ import annotations

from datetime import tzinfo

from ...core.side_lines import take_line
from ...db import Database
from ...spinal_cord.signal import Signal
from ..hippocampus.traces import Traces, block

_WORD = "FELT"


class Feelings:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._traces = Traces(db, zone, "felt")

    def take(self, message: Signal, answer: str) -> tuple[str, str]:
        """Keeps what the first step says she felt; the answer without that line."""
        rest, felt = take_line(answer, _WORD)
        self._traces.leave(message, felt)
        return rest, felt

    def shown(self, chat_id: int) -> str:
        """What she still feels, for a talk in this chat; 0: for a time of her own."""
        opening = "It came by itself and fades by itself."
        return block("you_feel", opening, self._traces.fresh(chat_id))

    def of_day(self, since: float) -> str:
        """All that stirred since she last slept."""
        return block("felt_today", "", self._traces.since(since))
