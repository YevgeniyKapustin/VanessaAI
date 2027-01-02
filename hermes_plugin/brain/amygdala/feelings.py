"""What stirs in her by itself and fades by itself.

She does not decide to feel. It comes with the first short step on a message, before
any thought: her quick look in a group, `stir.py` in private. It colours her next
talks, longer the stronger it is, and comes back with its person. In the night she
sees what stirred during the day.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import tzinfo

from ...db import Database
from ...spinal_cord.signal import Signal
from ..hippocampus.trace_store import FELT
from ..hippocampus.traces import Felt, Traces, block
from . import attitude
from .face import Face

_WORD = "FELT"


class Feelings:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self.face = Face()

        def warm(message: Signal, felt: Felt) -> None:
            _, strength, sign = felt
            attitude.felt(db, message.sender_id, sign, strength)
            self.face.stirred(*felt)

        self._traces = Traces(db, zone, FELT, warm)

    def take(self, message: Signal, answer: str, came: int = 0) -> tuple[str, str]:
        """Keeps what the first step says she felt; the answer without that line.

        ``came``: how things came out for her at that moment, 1, -1 or 0. A feeling
        she calls neither good nor bad is as good or bad as that.
        """
        rest, felt, _ = self._traces.take(message, answer, _WORD, came)
        return rest, felt

    def shown(self, chat_id: int, persons: Collection[int] = ()) -> str:
        """What she still feels, for a talk in this chat; 0: for a time of her own."""
        opening = "It came by itself and fades by itself."
        return block("you_feel", opening, self._traces.lines(chat_id, persons))

    def of_day(self, since: float) -> str:
        """All that stirred since she last slept."""
        return block("felt_today", "", self._traces.since(since))
