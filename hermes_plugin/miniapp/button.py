"""The button that opens the screen, in the private chat of who may see it."""

from __future__ import annotations

import logging
from typing import Any

from ..config.settings import settings
from .bots import page_url

logger = logging.getLogger(__name__)

# No word in it: the plugin does not know the owner's language.
_LABEL = "📖"


async def show_button(bot: Any) -> None:
    url = page_url()
    if url is None:
        return
    from telegram import MenuButtonWebApp, WebAppInfo
    from telegram.error import TelegramError

    button = MenuButtonWebApp(_LABEL, WebAppInfo(url))
    for person in settings.owner_ids | settings.page_readers:
        try:
            await bot.set_chat_menu_button(chat_id=person, menu_button=button)
        except TelegramError as exc:
            # Who never wrote to this bot has no chat with it.
            logger.info("no mini app button: %s", type(exc).__name__)
