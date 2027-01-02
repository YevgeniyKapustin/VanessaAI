"""What she holds in mind: what she does, means to do and waits for.

An answer (`thought.py`) or a message she sends by herself (`mind_notes.py`) changes
only what it names. She holds it while she thinks; between the talks it lies in
`hippocampus/intentions.py` and comes back with the chat, with the person or at its
moment. What she does about it is hers.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from datetime import tzinfo

from ...db import Database
from ..brainstem.tone import RESTED, Tone
from ..hippocampus.intentions import Held, Intentions
from .mind_keep import Keeping
from .mind_shown import item, other
from .thought import Thought

# Items of one chat before her eyes: rested, and hardly awake.
_HELD = (7, 3)
# Of her other talks even fewer come to mind.
_OTHERS = 2


class Mind:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._memory = Intentions(db)
        self._zone = zone

    def keep(self, chat_id: int, thought: Thought) -> Thought:
        """What she did not mention stays as it was."""
        return Keeping(self._memory, chat_id, self._zone, time.time()).keep(thought)

    def shown(self, chat_id: int, tone: Tone = RESTED) -> str:
        """For a talk in this chat."""
        block = "\n".join(self.lines(chat_id, tone))
        return f"<in_your_mind>\n{block}\n</in_your_mind>" if block else ""

    def besides(self, chat_id: int, person: int) -> str:
        """For any talk: the nearest of what she means to do in her other chats."""
        found = self._memory.besides(chat_id, person, time.time(), _OTHERS)
        if not found:
            return ""
        lines = "\n".join(other(one, self._zone) for one in found)
        return f"<you_also_mean_to>\n{lines}\n</you_also_mean_to>"

    def lines(self, chat_id: int, tone: Tone = RESTED) -> list[str]:
        """For her turn by herself; rested when she looks on purpose."""
        now = time.time()
        held = self._memory.before_eyes(chat_id, now, tone.room(*_HELD))
        return [item(one, self._zone, now) for one in held]

    def doing(self, chat_id: int) -> Held | None:
        held = self._memory.of(chat_id, time.time())
        return next((one for one in held if one.kind == "doing"), None)

    def everything(self, now: float) -> list[Held]:
        return self._memory.everything(now)

    def ripe(self, now: float) -> list[Held]:
        """She meant to do it by now and has not thought of it since."""
        return self._memory.ripe(now)

    def due(self, now: float) -> bool:
        return bool(self.ripe(now))

    def promised(self, now: float) -> Held | None:
        """What she means to do for people and gave no moment: as in a person, what is
        not finished comes back once her hands are free."""
        return next((one for one in self.ripe(now) if not one.moment), None)

    def came_up(self, numbers: Iterable[int]) -> None:
        for number in numbers:
            self._memory.came_up(number)

    def take(self, now: float) -> str:
        """For a turn by herself: what its moment brings up, and only once."""
        found = self.ripe(now)
        self.came_up(held.number for held in found)
        lines = "\n".join(
            f"- {_where(held)}: {item(held, self._zone, now)}" for held in found
        )
        opening = "You meant to do it by now."
        return f"<its_time>\n{opening}\n{lines}\n</its_time>" if lines else ""


def _where(held: Held) -> str:
    return f"in {held.chat_id}" if held.chat_id else "for yourself"
