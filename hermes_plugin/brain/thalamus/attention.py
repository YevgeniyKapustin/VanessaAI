"""Which messages of a group catch her: attention is limited and gets used to things.

A call always gets through. What does not catch her stays unread, and is before her
eyes at the next look or turn. Nothing of it decides what she answers.
"""

from __future__ import annotations

import math
import random
import time

from ...db import Database
from ...spinal_cord.signal import Signal
from ..amygdala import attitude
from ..amygdala.mood import mood
from ..basal_ganglia import habits
from ..basal_ganglia.glance import Glance
from ..brainstem.tone import Tone
from ..hippocampus import trace_store
from ..hypothalamus.tiredness import Tiredness
from .call import calls

# After her own words in a chat she is still in that talk for so long.
_JUST_SPOKE = 600
# Rested or half way there she looks up at anything new to her.
_WIDE = 2.0
# Each message let pass makes the chat this much more usual, up to so usual.
_GETS_USED, _MOST_USED = 0.15, 0.85
# Quiet makes it new again, about threefold in so many seconds.
_WEARS_OFF = 30 * 60


class Attention:
    def __init__(self, db: Database, tiredness: Tiredness) -> None:
        self._db = db
        self._tiredness = tiredness
        # chat: how used she is to its flow, and since when. Lost at a restart.
        self._used: dict[int, tuple[float, float]] = {}

    def catches(self, message: Signal, work: str | None) -> bool:
        """``work``: her turn running in this chat now."""
        now, rhythm = time.time(), self._tiredness.rhythm
        if calls(message):
            return True
        state = rhythm.state(now)
        if state.asleep and not rhythm.up(state, now):
            return False
        if work or self._spoke(message.chat_id, now):
            return True
        return random.random() < self._chance(message, now)  # noqa: S311

    def looked(self, chat_id: int, glance: Glance) -> None:
        """What came of her look changes how new the chat is to her."""
        if glance.reason == "look_failed":
            return
        now = time.time()
        used = self._used_to(chat_id, now)
        used += _GETS_USED * max(0.0, _MOST_USED - used)
        if glance.speak or glance.reaction or glance.line:
            used = 0.0
        self._used[chat_id] = (used, now)

    def _chance(self, message: Signal, now: float) -> float:
        alertness = self._tiredness.alertness(now)
        new = 1 - self._used_to(message.chat_id, now)
        chance = min(1.0, _WIDE * alertness) * new
        chance = min(1.0, chance * self._drawn(message.chat_id, now, alertness))
        return 1 - (1 - chance) * self._missed(message, now)

    def _drawn(self, chat_id: int, now: float, alertness: float) -> float:
        """Where joining in has gone well more catches her, where badly less."""
        tone = Tone(alertness, mood(self._db, now, alertness))
        return 1 + 0.5 * habits.lean(self._db, "joined", chat_id, tone)

    def _missed(self, message: Signal, now: float) -> float:
        """Who matters to her is missed less: by this part of the usual."""
        # A live feeling halves it; of that and what she feels for them the stronger.
        stirs = 0.5 if self._stirs(message, now) else 1.0
        warmth = attitude.of(self._db, message.sender_id)
        return min(stirs, 1 - 0.5 * abs(warmth))

    def _used_to(self, chat_id: int, now: float) -> float:
        used, at = self._used.get(chat_id, (0.0, now))
        return used * math.exp((at - now) / _WEARS_OFF)

    def _spoke(self, chat_id: int, now: float) -> bool:
        return bool(
            self._db.rows(
                "SELECT 1 FROM messages WHERE chat_id = ? AND role = 'assistant' "
                "AND created_at > ? LIMIT 1",
                chat_id,
                now - _JUST_SPOKE,
            )
        )

    def _stirs(self, message: Signal, now: float) -> bool:
        only = trace_store.only_chat(message.chat_id)
        return any(
            trace.user_id == message.sender_id
            and trace.kind == trace_store.FELT
            and only in (None, trace.chat_id)
            for trace in trace_store.alive(self._db, now)
        )
