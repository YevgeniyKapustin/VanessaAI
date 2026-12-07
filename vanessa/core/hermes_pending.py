"""Work lookups Vanessa queued whose result is not in the chat yet.

Per chat and sender, this agent process only. The Retrieve stage notes a
lookup when it queues it. The posted Hermes follow-up (it replies to the
request message) or a cancellation removes it. An entry older than
``window_seconds`` (the longest run) is gone: the worker gave up on it. A
restart forgets every entry, as the worker forgets its runs.

The planner sees the sender's running lookups, so the model decides whether
a message stops one; compose knows a result is still coming.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

#: Lookups kept per chat (the newest ones).
MAX_PER_CHAT = 8


@dataclass(frozen=True, slots=True)
class PendingLookup:
    """One running lookup as the turn sees it."""

    message_id: int | None
    question: str
    age_seconds: float


@dataclass(frozen=True, slots=True)
class _Entry:
    message_id: int | None
    sender_id: int | None
    question: str
    started: float


class PendingLookups:
    """Queued lookups without a posted result, per chat."""

    def __init__(
        self,
        *,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._window = window_seconds
        self._clock = clock
        self._by_chat: dict[int, list[_Entry]] = {}

    def note(
        self, chat_id: int, *, message_id: int | None, sender_id: int | None, question: str
    ) -> None:
        """Remember a lookup queued just now for ``message_id``."""
        entry = _Entry(message_id, sender_id, question.strip(), self._clock())
        self._by_chat[chat_id] = [*self._fresh(chat_id), entry][-MAX_PER_CHAT:]

    def finish(self, chat_id: int, message_id: int | None) -> None:
        """The result that replies to ``message_id`` was posted."""
        if message_id is None:
            return
        self._keep(chat_id, lambda entry: entry.message_id != message_id)

    def drop_sender(self, chat_id: int, sender_id: int | None) -> None:
        """The sender asked to stop: none of their lookups counts as running."""
        self._keep(chat_id, lambda entry: entry.sender_id != sender_id)

    def for_sender(self, chat_id: int, sender_id: int | None) -> tuple[PendingLookup, ...]:
        """The sender's running lookups in this chat, oldest first."""
        now = self._clock()
        return tuple(
            PendingLookup(entry.message_id, entry.question, now - entry.started)
            for entry in self._fresh(chat_id)
            if entry.sender_id == sender_id
        )

    def _keep(self, chat_id: int, keep: Callable[[_Entry], bool]) -> None:
        self._by_chat[chat_id] = [entry for entry in self._fresh(chat_id) if keep(entry)]

    def _fresh(self, chat_id: int) -> list[_Entry]:
        oldest = self._clock() - self._window
        return [entry for entry in self._by_chat.get(chat_id, []) if entry.started >= oldest]
