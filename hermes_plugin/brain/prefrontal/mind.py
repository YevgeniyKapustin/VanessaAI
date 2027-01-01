"""What she holds in mind: what she does, means to do and waits for.

An answer (`thought.py`) or a message she sends by herself (`mind_notes.py`) changes
only what it names. She holds it while she thinks; between the talks it lies in
`hippocampus/intentions.py` and comes back with the chat, with the person or at its
moment. What she does about it is hers.
"""

from __future__ import annotations

import time
from datetime import tzinfo

from ...db import Database
from ..hippocampus.intentions import Intentions
from .mind_keep import Keeping
from .mind_shown import item, other
from .thought import Thought

# Of her other talks even fewer come to mind.
_OTHERS = 2


class Mind:
    def __init__(self, db: Database, zone: tzinfo) -> None:
        self._memory = Intentions(db)
        self._zone = zone

    def keep(self, chat_id: int, thought: Thought) -> Thought:
        """What she did not mention stays as it was."""
        return Keeping(self._memory, chat_id, self._zone, time.time()).keep(thought)

    def shown(self, chat_id: int) -> str:
        """For a talk in this chat."""
        block = "\n".join(self.lines(chat_id))
        return f"<in_your_mind>\n{block}\n</in_your_mind>" if block else ""

    def besides(self, chat_id: int, person: int) -> str:
        """For any talk: the nearest of what she means to do in her other chats."""
        found = self._memory.besides(chat_id, person, time.time(), _OTHERS)
        if not found:
            return ""
        lines = "\n".join(other(one, self._zone) for one in found)
        return f"<you_also_mean_to>\n{lines}\n</you_also_mean_to>"

    def lines(self, chat_id: int) -> list[str]:
        """For her free time."""
        now = time.time()
        held = self._memory.before_eyes(chat_id, now)
        return [item(one, self._zone, now) for one in held]

    def due(self, now: float) -> bool:
        """She meant to do something by now and has not thought of it since."""
        return bool(self._memory.ripe(now))

    def take(self, now: float) -> str:
        """For a free time that begins: what its moment brings up, and only once."""
        found = self._memory.ripe(now)
        for held in found:
            self._memory.came_up(held.number)
        lines = "\n".join(
            f"- in {held.chat_id}: {item(held, self._zone, now)}" for held in found
        )
        opening = "You meant to do it in your chats by now."
        return f"<its_time>\n{opening}\n{lines}\n</its_time>" if lines else ""
