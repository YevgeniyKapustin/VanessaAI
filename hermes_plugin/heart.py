"""What runs between the messages: posts, photos, her free time and sleep."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .arrival import hold_early
from .bootstrap import open_groups
from .inbound import bot_label
from .journal import Journal
from .miniapp import show_button
from .outbox import Outbox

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
        self._ctx.register_platform_handler("telegram", self.on_connect)

    def on_connect(self, application: Any, adapter: Any) -> None:
        """Runs on the gateway loop at every Telegram connect."""
        self._adapter = adapter
        logger.info("loaded %s", _version())
        self._open_groups()
        hold_early(application, adapter)
        from telegram.ext import MessageReactionHandler

        self._outbox.connect(application.bot, adapter)
        self._fresh_bot = application.bot
        application.add_handler(
            MessageReactionHandler(self._on_reaction), group=_HANDLER_GROUP
        )
        if all(task.done() for task in self._tasks):
            jobs = (self._set_menus, self._keep_groups_open, *self._jobs)
            self._tasks = [
                self._ctx.spawn_task(self._beat(job), name="vanessa:heart")
                for job in jobs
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
    """The commit self_deploy.sh stamped on this install; she checks it loaded."""
    stamp = Path(__file__).with_name("VERSION")
    return stamp.read_text(encoding="utf-8").strip() if stamp.exists() else "dev"
