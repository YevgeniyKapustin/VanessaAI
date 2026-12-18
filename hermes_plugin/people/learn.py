"""Learn about people from the talk, in the background, on the host's model."""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..core.messages import ContextMessage
from ..core.metrics_schema import PersonMetrics
from ..db import Database
from ..journal import Journal
from .archive import Archive

if TYPE_CHECKING:
    # The initiative package reads people: a runtime import would be a loop.
    from ..initiative import Threads

logger = logging.getLogger(__name__)

_EVERY_MESSAGES = 25
_MAX_TRANSCRIPT = 120
Ask = Callable[..., Awaitable[str]]


@lru_cache(maxsize=1)
def _template() -> str:
    return (Path(__file__).parent / "learn.md").read_text(encoding="utf-8")


def _line(message: ContextMessage) -> str:
    if message.role == "assistant":
        return f"[you] {message.content}"
    return (
        f"[{message.sender_name} (id:{message.sender_telegram_id})] {message.content}"
    )


def _parse(raw: str) -> dict[str, Any]:
    """The outermost JSON object of the answer; {} when there is none."""
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < start:
        return {}
    try:
        data = json.loads(raw[start : end + 1])
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _dicts(value: Any) -> list[dict[str, Any]]:
    return (
        [item for item in value if isinstance(item, dict)]
        if isinstance(value, list)
        else []
    )


class Learner:
    def __init__(
        self,
        db: Database,
        journal: Journal,
        archive: Archive,
        ask: Ask,
        threads: Threads,
    ) -> None:
        self._db = db
        self._journal = journal
        self._archive = archive
        self._ask = ask
        self._threads = threads
        self._busy: set[int] = set()

    async def tick(self) -> None:
        for chat_id in self._journal.groups():
            await self.maybe_learn(chat_id)

    async def maybe_learn(self, chat_id: int) -> None:
        """One pass per ``_EVERY_MESSAGES`` new messages of a chat."""
        mark = f"learned:{chat_id}"
        newest, talk = self._journal.since(chat_id, self._db.mark(mark) or 0)
        if len(talk) < _EVERY_MESSAGES or chat_id in self._busy:
            return
        self._busy.add(chat_id)
        try:
            await self._learn(chat_id, talk[-_MAX_TRANSCRIPT:])
        except Exception:
            # The mark still moves: a bad batch must not be paid for again.
            logger.warning("learning pass failed: chat=%s", chat_id, exc_info=True)
        finally:
            self._db.set_mark(mark, newest)
            self._busy.discard(chat_id)

    async def _learn(self, chat_id: int, talk: list[ContextMessage]) -> None:
        humans = {
            item.sender_telegram_id
            for item in talk
            if item.role == "user"
            and item.sender_telegram_id
            and not (item.sender_name or "").startswith("[бот ")
        }
        cards = "\n".join(self._card(user_id, chat_id) for user_id in sorted(humans))
        prompt = (
            _template()
            .replace("{now}", self._threads.now_text())
            .replace("{cards}", cards)
            .replace("{transcript}", "\n".join(map(_line, talk)))
        )
        data = _parse(await self._ask(prompt, purpose="learn"))
        for item in _dicts(data.get("people")):
            self._apply_person(item, humans, chat_id)
        for item in _dicts(data.get("notes")):
            self._archive.add(
                str(item.get("kind") or ""),
                str(item.get("text") or ""),
                chat_id=chat_id,
                title=str(item.get("title") or ""),
            )
        self._threads.take(_dicts(data.get("threads")), humans, chat_id)

    def _card(self, user_id: int, chat_id: int) -> str:
        person = self._archive.person(user_id)
        if person is None:
            return f"- id:{user_id}"
        known = self._archive.facts(user_id, chat_id, 15)
        facts = "; ".join(note.body for note in known)
        return (
            f"- {person.name} (id:{user_id}). {person.portrait} Known: {facts or '—'}"
        )

    def _apply_person(
        self, item: dict[str, Any], humans: set[int | None], chat_id: int
    ) -> None:
        raw_id = str(item.get("id") or "")
        user_id = int(raw_id) if raw_id.isdigit() else None
        if user_id is None or user_id not in humans:
            return
        metrics = item.get("metrics")
        self._archive.update(
            user_id,
            portrait=str(item.get("portrait") or ""),
            metrics=PersonMetrics.from_dict(metrics)
            if isinstance(metrics, dict)
            else None,
        )
        for kind, key in (("fact", "facts"), ("quote", "quotes")):
            values = item.get(key)
            for text in values if isinstance(values, list) else ():
                self._archive.add(kind, str(text), chat_id=chat_id, user_id=user_id)
