"""Vanessa as a Hermes plugin: install it and the agent becomes her."""

from __future__ import annotations

from typing import Any


def register(ctx: Any) -> None:
    from plugins.plugin_storage import plugin_data_dir

    from .brainstem.bootstrap import read_rules, set_up_hermes
    from .brainstem.jobs import build_heart
    from .config.settings import configure
    from .hippocampus.memory_tools import MemoryTools
    from .motor_cortex.stickers import Stickers
    from .motor_cortex.tool_schemas import manual
    from .prefrontal.character import Character
    from .shared import build_shared
    from .spinal_cord.api_chat import ApiChat, Ids
    from .spinal_cord.api_chat.forms import give_back_forms
    from .spinal_cord.places import PLACES
    from .spinal_cord.platforms import API, has_telegram
    from .spinal_cord.requests import Requests
    from .spinal_cord.telegram.chat import prepare_telegram, register_telegram
    from .spinal_cord.telegram.connect import Connection
    from .spinal_cord.telegram.setup import QUIET, STOCK
    from .thalamus.turns import Turns

    settings, telegram = configure(ctx.get_config), has_telegram()
    set_up_hermes(QUIET if telegram else {}, STOCK)
    shared = build_shared(ctx.llm, settings)
    if telegram:
        prepare_telegram(ctx, shared)
    else:
        give_back_forms(shared.db)

    turns, stickers = Turns(str(plugin_data_dir("vanessa")), PLACES), Stickers()
    bot = Connection(shared.journal, shared.outbox)
    heart = build_heart(ctx, shared, bot.jobs)
    bot_tools = register_telegram(ctx, shared, turns, stickers, telegram=telegram)
    app = ApiChat(Ids(shared.db), shared, heart)
    app.register(ctx)
    memory = MemoryTools(shared, lambda: turns.message() or app.current())
    memory.register(ctx, (*PLACES, API))
    rules = read_rules(settings.work_rules)
    character = Character(turns, stickers, manual(bot_tools.schemas), rules)
    Requests(character, PLACES).register(ctx)
    shared.answers.register(ctx)
    bot.register(ctx, heart.start)
