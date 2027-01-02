"""What she brings into a talk herself: her day, mood, feelings, thoughts and hopes."""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, tzinfo

from ...config.settings import settings
from ...core.messages import ContextMessage
from ...db import Database
from ...spinal_cord.signal import Signal
from ..accumbens.log import InitiativeLog
from ..accumbens.outcomes import Outcomes
from ..amygdala.attitude import Before
from ..amygdala.feelings import Feelings
from ..amygdala.mood import mood
from ..basal_ganglia import habits
from ..brainstem.tone import Tone
from ..cingulate import slips
from ..cingulate.stream import Stream
from ..hippocampus.days import Days
from ..hippocampus.reminded import Reminded
from ..hypothalamus.tiredness import Tiredness
from ..prefrontal.mind import Mind
from ..thalamus.call import calls
from .space import Space

# Of her own thoughts: a glimpse in a talk, more when she is by herself.
_IN_A_TALK, _BY_HERSELF = 2, 5


@dataclass(frozen=True, slots=True)
class Inside:
    db: Database
    zone: tzinfo
    days: Days
    feelings: Feelings
    outcomes: Outcomes
    tiredness: Tiredness
    stream: Stream
    mind: Mind
    said: InitiativeLog
    reminded: Reminded
    space: Space

    def tone(self) -> Tone:
        """How awake she is and in what mood, right now."""
        now = time.time()
        alertness = self.tiredness.alertness(now)
        return Tone(alertness, mood(self.db, now, alertness))

    def day(self, now: float, tone: Tone) -> str:
        return self.tiredness.shown(now, tone.mood)

    def anywhere(
        self,
        messages: Sequence[Signal],
        log: Sequence[ContextMessage],
        tone: Tone,
        *,
        turn: bool,
    ) -> tuple[str, ...]:
        """With her in every talk, an app's too. Only a turn knows her hours."""
        message = messages[-1]
        now, chat_id = datetime.now(self.zone), message.chat_id
        persons = {item.sender_id for item in messages}
        hours = f" {self.tiredness.hours(now.timestamp())}" if turn else ""
        return (
            f"<now{hours}>{now:%Y-%m-%d %H:%M, %A}</now>",
            self.day(now.timestamp(), tone),
            self.on_mind(),
            self.feelings.shown(chat_id, persons),
            self.outcomes.shown(chat_id, persons, log),
            self._thought(),
            self._besides(message) if settings.other_chats else "",
        )

    def on_mind(self) -> str:
        return self.days.on_mind() if settings.reflection else ""

    def _besides(self, message: Signal) -> str:
        return self.mind.besides(message.chat_id, message.sender_id)

    def _thought(self) -> str:
        """What she has been up to; it may touch any of her chats."""
        shown = settings.activity and settings.other_chats
        return self.stream.shown(_IN_A_TALK) if shown else ""

    def here(self, chat_id: int, tone: Tone) -> tuple[str, ...]:
        """Of this chat alone: what she had in mind and hoped for, and a slip."""
        return (
            self.mind.shown(chat_id, tone),
            self.said.hoped(chat_id, self.zone),
            slips.shown(self.db, chat_id, self.zone),
        )

    def around(self, chat_id: int) -> str:
        """Where her body is, all of it for a talk in that place."""
        if self.space.is_in(chat_id):
            return self.space.shown()
        return self.space.in_short() if settings.other_chats else ""

    def draws(self, messages: Sequence[Signal], tone: Tone, *forms: str) -> str:
        """How the deed at hand draws her here, by what came of it before."""
        called = any(item.private or calls(item) for item in messages)
        acts = ("answered" if called else "joined", *forms)
        return habits.block(self.db, acts, messages[-1].chat_id, tone)

    def in_voice(self, chat_id: int) -> tuple[str, ...]:
        """How she is, for her words: it is heard in them."""
        now = datetime.now(self.zone).timestamp()
        there = self.space.shown() if self.space.is_in(chat_id) else ""
        return self.day(now, self.tone()), self.feelings.shown(chat_id), there

    def stir(self, message: Signal, answer: str) -> tuple[str, str]:
        """Keeps what the first step on a message says came to her by itself.

        The answer without those lines, and what they said, for the log.
        """
        tone = self.tone()
        answer, slip = slips.take(self.db, message, answer)
        answer, came, sign = self.outcomes.take(message, answer)
        before = Before(tone, slipped=bool(slip))
        answer, felt = self.feelings.take(message, answer, sign, before)
        answer, back = self.reminded.take(message, answer)
        said = f"felt: {felt} / came out: {came} / reminds: {back} / slipped: {slip}"
        return answer, said

    def of_day(self, since: float) -> tuple[str, ...]:
        """What she woke up with, what came to her and what she did since she slept."""
        return (
            self.on_mind(),
            self.feelings.of_day(since),
            self.outcomes.of_day(since),
            slips.of_day(self.db, since, self.zone),
            self.stream.done(since),
        )

    def alone(self, now: float) -> str:
        """For her turn by herself: how she is and what she has in mind to do."""
        tone = self.tone()
        blocks = (
            self.day(now, tone),
            self.on_mind(),
            self.feelings.shown(0),
            self.outcomes.shown(0),
            self.mind.shown(0, tone),
            self.mind.take(now),
            self.stream.shown(_BY_HERSELF),
            self.space.shown() if settings.other_chats else "",
        )
        return "\n".join(filter(None, blocks))
