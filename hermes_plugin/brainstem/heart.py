"""What runs between the messages: posts, photos, her free time and sleep."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from contextvars import Context
from pathlib import Path
from typing import Any

from ..hippocampus.journal import Journal
from ..miniapp import show_button
from ..spinal_cord.arrival import hold_early
from ..spinal_cord.inbound import bot_label
from ..spinal_cord.outbox import Outbox
from ..spinal_cord.platforms import API, TELEGRAM
from .bootstrap import open_groups
from .scope import gateway_loop

logger = logging.getLogger(__name__)

_BEAT_SECONDS = 30.0
# Any group but the core ones: PTB runs one handler per group.
_HANDLER_GROUP = 77
Job = Callable[[], Awaitable[None]]
Scope = Callable[[], Any]


class Heart:
    def __init__(
        self,
        ctx: Any,
        journal: Journal,
        outbox: Outbox,
        jobs: list[Job],
        scope: Scope = contextlib.nullcontext,
    ) -> None:
        """``scope``: what a job runs in, the keys of the profile."""
        self._ctx = ctx
        self._journal = journal
        self._outbox = outbox
        self._jobs = jobs
        self._scope = scope
        self._tasks: list[asyncio.Task] = []
        self._fresh_bot: Any = None
        self._adapter: Any = None

    def register(self) -> None:
        self._ctx.register_platform_handler(TELEGRAM, self.on_connect)
        self._ctx.register_platform_handler(API, self.on_api)

    def on_connect(self, application: Any, adapter: Any) -> None:
        """Runs on the gateway loop at every Telegram connect."""
        self._adapter = adapter
        logger.info("loaded %s", _version())
        self._open_groups()
        hold_early(application, adapter)
        from telegram.ext import MessageReactionHandler

        self._outbox.connect(adapter)
        self._fresh_bot = application.bot
        application.add_handler(
            MessageReactionHandler(self._on_reaction), group=_HANDLER_GROUP
        )
        self._start()

    def on_api(self, _app: Any, _adapter: Any) -> None:
        """Runs on the gateway loop when Hermes opens its API."""
        self._start()

    def wake(self) -> None:
        """From a turn of hers: the API of a gateway with several profiles is opened
        by the main one alone, the others never hear of it."""
        loop = gateway_loop()
        if loop is not None and not self._is_on():
            # A context of its own, or her life would run as a part of that turn.
            loop.call_soon_threadsafe(self._start, context=Context())

    def _is_on(self) -> bool:
        return any(not task.done() for task in self._tasks)

    def _start(self) -> None:
        if self._is_on():
            return
        jobs = (self._set_menus, self._keep_groups_open, *self._jobs)
        self._tasks = [
            self._ctx.spawn_task(self._beat(job), name="vanessa:heart") for job in jobs
        ]

    async def _beat(self, job: Job) -> None:
        """One loop per job: a slow one, a reminder must not wait."""
        while True:
            await asyncio.sleep(_BEAT_SECONDS)
            try:
                async with self._scope():
                    await job()
            except Exception:
                logger.exception("background job failed")

    async def _keep_groups_open(self) -> None:
        """Hermes forgets them when it reads an edited config again."""
        if self._adapter is not None:
            self._open_groups()

    def _open_groups(self) -> None:
        opened = open_groups(self._adapter, self._journal.enabled_groups())
        self._journal.set_configured_groups(opened)

    async def _set_menus(self) -> None:
        """Hermes lists its own commands in every chat; groups don't need them.

        The owner's private chat gets the button of the mini app instead.
        """
        bot, self._fresh_bot = self._fresh_bot, None
        if bot is None:
            return
        from telegram import BotCommandScopeAllGroupChats, BotCommandScopeDefault

        for scope in (BotCommandScopeDefault(), BotCommandScopeAllGroupChats()):
            await bot.delete_my_commands(scope=scope)
        await show_button(bot)

    async def _on_reaction(self, update: Any, _context: Any) -> None:
        change = update.message_reaction
        emoji = " ".join(
            item.emoji for item in change.new_reaction if getattr(item, "emoji", None)
        )
        if not emoji or change.chat.id not in self._journal.groups():
            return
        user = change.user
        name = (user.first_name or user.username) if user else "anonymous"
        if user and user.is_bot:
            name = bot_label(name)
        self._journal.add_reaction(
            change.chat.id, change.message_id, (user.id if user else None, name), emoji
        )


def _version() -> str:
    """5.<commits> and the commit, as self_deploy.sh stamped them on this install."""
    stamp = Path(__file__).parents[1] / "VERSION"
    return stamp.read_text(encoding="utf-8").strip() if stamp.exists() else "dev"
