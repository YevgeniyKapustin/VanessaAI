"""Better or worse than she expected: what comes back to her words.

It comes with the first short step on a message, as a feeling does. What she
expected of a message of her own she wrote down herself (`log.py`); of an answer in a
talk she judges by the talk. A reaction to her words needs no model: it is read from
the journal, stronger the more people gave one.
"""

from __future__ import annotations

import time
from collections.abc import Collection
from datetime import UTC, datetime, tzinfo
from html import escape

from ...core.messages import ContextMessage
from ...db import Database
from ...spinal_cord.signal import Signal
from ..basal_ganglia import deeds
from ..hippocampus import reactions, trace_store
from ..hippocampus.traces import Traces, block, place, strength_word

_WORD = "CAME OUT"
# Messages of hers with reactions shown at once and of a day, and of each so much.
_SHOWN, _OF_DAY, _BEGINNING = 5, 40, 60


class Outcomes:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._db = db
        self._zone = zone
        self._traces = Traces(db, zone, trace_store.CAME_OUT)

    def take(self, message: Signal, answer: str) -> tuple[str, str, int]:
        """Keeps how it came out for her; the answer without that line, and the sign."""
        rest, felt = self._traces.take(message, answer, _WORD)
        what, strength, sign = felt
        if strength:
            deeds.came_out(self._db, message, felt)
        return rest, what, sign

    def shown(
        self,
        chat_id: int,
        persons: Collection[int] = (),
        log: Collection[ContextMessage] = (),
    ) -> str:
        """``log``: the talk before her eyes, its reactions are not told twice."""
        now = time.time()
        found = reactions.alive(self._db, now, trace_store.only_chat(chat_id))
        seen = {item.created_at for item in log if item.role == "reaction"}
        new = [
            one
            for one in found
            if one.chat_id != chat_id or datetime.fromtimestamp(one.at, UTC) not in seen
        ]
        lines = [self._traces.lines(chat_id, persons)]
        lines += [
            self._line(one, chat_id, strength_word(one.level(now)))
            for one in new[:_SHOWN]
        ]
        opening = "What came back to you."
        return block("it_came_out", opening, "\n".join(filter(None, lines)))

    def of_day(self, since: float) -> str:
        found = reactions.answers(self._db, since)[-_OF_DAY:]
        lines = [self._traces.since(since)]
        lines += [self._line(one, 0, "") for one in found]
        return block("came_out_today", "", "\n".join(filter(None, lines)))

    def _line(self, one: reactions.Answer, here: int, how: str) -> str:
        where = "" if one.chat_id == here else place(one.chat_id)
        moment = f"{datetime.fromtimestamp(one.at, self._zone):%H:%M}"
        who = ", ".join(f"{name} {emoji}" for name, emoji in one.who)
        words = " ".join(one.text.split())
        cut = "…" if len(words) > _BEGINNING else ""
        on = f"«{words[:_BEGINNING]}{cut}»" if words else "your message"
        return f"- {moment}, {escape(who, quote=False)}{where}{how}: on {escape(on, quote=False)}"
