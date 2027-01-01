"""The moment the bot is on: what it listens to besides messages, its menus and groups."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ...brain.hippocampus.journal import Journal
from ...config.owners import is_owner
from ...miniapp import show_button
from ..outbox import Outbox
from ..platforms import TELEGRAM
from ..reach import is_heard
from ..signal import bot_label
from .arrival import hold_early
from .setup import open_groups

# Any group but the core ones: PTB runs one handler per group.
_HANDLER_GROUP = 77


class Connection:
    def __init__(self, journal: Journal, outbox: Outbox) -> None:
        self._journal = journal
        self._outbox = outbox
        self._start: Callable[[], None] = lambda: None
        self._fresh_bot: Any = None
        self._adapter: Any = None
        # For her heart, between the messages.
        self.jobs = (self._set_menus, self._keep_groups_open)

    def register(self, ctx: Any, start: Callable[[], None]) -> None:
        """``start``: begins her life between the messages."""
        self._start = start
        ctx.register_platform_handler(TELEGRAM, self.on_connect)

    def on_connect(self, application: Any, adapter: Any) -> None:
        """Runs on the gateway loop at every Telegram connect."""
        from telegram.ext import MessageReactionHandler

        self._adapter = adapter
        self._open_groups()
        hold_early(application, adapter)
        self._outbox.connect(adapter)
        self._fresh_bot = application.bot
        application.add_handler(
            MessageReactionHandler(self._on_reaction), group=_HANDLER_GROUP
        )
        self._start()

    async def _keep_groups_open(self) -> None:
        """Hermes forgets them when it reads an edited config again."""
        if self._adapter is not None:
            self._open_groups()

    def _open_groups(self) -> None:
        groups = self._journal.enabled_groups()
        ours = [chat_id for chat_id in groups if not is_heard(chat_id)]
        opened = open_groups(self._adapter, ours)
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
        chat_id = change.chat.id
        # Her groups, and the private chats she answers in: nobody else's.
        if chat_id not in self._journal.groups() and not is_owner(chat_id):
            return
        user = change.user
        if user:
            self._journal.take_back(chat_id, change.message_id, user.id)
        emoji = " ".join(
            item.emoji for item in change.new_reaction if getattr(item, "emoji", None)
        )
        if emoji:
            self._note_reaction(chat_id, change.message_id, user, emoji)

    def _note_reaction(
        self, chat_id: int, message_id: int, user: Any, emoji: str
    ) -> None:
        from gateway import rich_sent_store

        name = (user.first_name or user.username) if user else "anonymous"
        if user and user.is_bot:
            name = bot_label(name)
        # The journal has no ids of her answers in a talk: Hermes knows what it sent.
        sent = rich_sent_store.lookup(str(chat_id), str(message_id))
        who = (user.id if user else None, name)
        self._journal.add_reaction(chat_id, message_id, who, emoji, sent)
