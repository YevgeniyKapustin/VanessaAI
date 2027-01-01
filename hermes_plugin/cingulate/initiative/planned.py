"""Posts and tasks she meant to do around a set time: the moment is hers."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from functools import partial

from ...broca.speech import Speech
from ...hippocampus.journal import Journal
from ...prefrontal.mind import Mind
from ...prefrontal.mind_notes import ASK
from ...prefrontal.schedule import Post, Posts, keep_urls
from ...prefrontal.schedule.posts import local
from ...prefrontal.thought import Thought
from . import task
from .next_time import NextTime
from .offer import CHOICE, HINT, Ask, Later, Offer, retry_later, transcript, weigh
from .situation import Situation

logger = logging.getLogger(__name__)

_RECENT = 15
_SAY = """You meant to write this in the chat; you thought of it for {when}:
<planned>
{text}
</planned>
What was wished about time: <wish>{wish}</wish>

The last messages of the chat:
<talk>
{talk}
</talk>

If you write: what you want to say, with the content above and every link. Your
voice finds the words. Add no facts that are not there.
Somebody asked you for this once, so it matters to them: [silent] fits only
when it no longer makes sense, for example the talk already covered it.

"""


class Planned:
    def __init__(
        self,
        posts: Posts,
        journal: Journal,
        mind: Mind,
        situation: Situation,
        ask: Ask,
        speech: Speech,
        address: Callable[[int], str],
    ) -> None:
        """``address``: how Hermes names a chat to send something there."""
        self._address = address
        self._posts = posts
        self._journal = journal
        self._mind = mind
        self._situation = situation
        self._ask = ask
        self._speech = speech
        self._next = NextTime(posts, situation, ask)

    async def offer(self, chat_id: int, now: float) -> Offer | Later | None:
        for post in self._posts.due(chat_id, now):
            offer = await self._look(post, now)
            if offer is not None:
                return offer
        return None

    async def _look(self, post: Post, now: float) -> Offer | None:
        if post.done_at is not None:
            await self._next.pick(post, now)
            return None
        thought, choice = await self._choose(post, now)
        if not (post.task or isinstance(choice, Later)):
            choice = await self._worded(choice, post, now)
        if isinstance(choice, Later):
            self._posts.rest(post, choice.at)
            return None
        return self._act(post, choice, partial(self._settle, post, thought, now))

    async def _worded(self, point: str, post: Post, now: float) -> str | Later:
        if not point:
            return ""
        try:
            return await asyncio.to_thread(self._speech.message, point, post.chat_id)
        except ValueError as error:
            logger.warning("planned post waits: id=%s, %s", post.id, error)
            return retry_later(now)

    def _settle(self, post: Post, thought: Thought, now: float) -> None:
        self._posts.settle(post, now)
        self._mind.keep(post.chat_id, thought)

    def _act(self, post: Post, choice: str, done: Callable[[], None]) -> Offer | None:
        """A message to send, or None when the post is settled here."""
        if choice and not post.task:
            return Offer(keep_urls(choice, post.text), "planned", None, done)
        if choice:
            task.start(post, self._address(post.chat_id))
            logger.info("initiative: task started id=%s", post.id)
        done()
        return None

    async def _choose(self, post: Post, now: float) -> tuple[Thought, str | Later]:
        zone = self._situation.zone
        ask, choice = (task.ASK, task.CHOICE) if post.task else (_SAY, CHOICE)
        prompt = (
            ask.replace("{when}", f"{local(post.next_run, zone):%A %d.%m %H:%M}")
            .replace("{wish}", post.wish or "—")
            .replace("{text}", post.text)
            .replace("{talk}", transcript(self._journal.talk(post.chat_id, _RECENT)))
        ) + choice.replace("{situation}", self._situation.describe(post.chat_id, now))
        if held := self._mind.shown(post.chat_id):
            prompt += f"\n\nWhat you have in mind about this chat now:\n{held}"
        try:
            raw = await self._ask(
                f"{prompt}{ASK}\n{HINT}", purpose="planned", persona=True
            )
        except Exception:
            logger.warning("planned post failed: id=%s", post.id, exc_info=True)
            return Thought(), retry_later(now)
        return weigh(raw, zone, now)
