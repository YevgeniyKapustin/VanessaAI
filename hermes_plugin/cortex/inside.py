"""What she brings into a talk herself: her day, mood, feelings, plans and hopes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, tzinfo

from ..accumbens.log import InitiativeLog
from ..amygdala.feelings import Feelings
from ..config.settings import settings
from ..hippocampus.diary import Diary
from ..hypothalamus.tiredness import Tiredness
from ..prefrontal.awaited import Awaited
from ..prefrontal.plans import Plans


@dataclass(frozen=True, slots=True)
class Inside:
    zone: tzinfo
    diary: Diary
    feelings: Feelings
    tiredness: Tiredness
    plans: Plans
    awaited: Awaited
    said: InitiativeLog

    def anywhere(self, chat_id: int) -> tuple[str, ...]:
        """With her in every talk, an app's too."""
        now = datetime.now(self.zone)
        return (
            f"<now>{now:%Y-%m-%d %H:%M, %A}</now>",
            self.tiredness.shown(now.timestamp()),
            self.diary.on_mind() if settings.reflection else "",
            self.feelings.shown(chat_id),
            self.plans.shown_ahead(now.timestamp()) if settings.free_time else "",
        )

    def here(self, chat_id: int) -> tuple[str, ...]:
        """Of this chat alone: whose word she waits for, what she hoped for."""
        return self.awaited.shown(chat_id), self.said.hoped(chat_id, self.zone)

    def alone(self, now: float) -> str:
        """For her free time: how she is and what she has in mind to do."""
        blocks = (
            self.tiredness.shown(now),
            self.feelings.shown(0),
            self.plans.take(now),
            self.plans.shown_ahead(now),
        )
        return "\n".join(filter(None, blocks))
