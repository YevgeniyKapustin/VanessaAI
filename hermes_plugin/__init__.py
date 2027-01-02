"""Vanessa as a Hermes plugin: install it and the agent becomes her."""

from __future__ import annotations

from typing import Any


def register(ctx: Any) -> None:
    from plugins.plugin_storage import plugin_data_dir

    from .brain.brainstem.bootstrap import read_rules, set_up_hermes
    from .brain.brainstem.jobs import build_heart
    from .brain.hippocampus.memory_tools import MemoryTools
    from .brain.motor_cortex.tool_schemas import manual
    from .brain.motor_cortex.tools import Tools
    from .brain.prefrontal.character import Character
    from .brain.thalamus.turns import Turns
    from .config.settings import configure
    from .shared import build_shared
    from .spinal_cord.api_chat import ApiChat, Ids
    from .spinal_cord.api_chat.forms import give_back_forms
    from .spinal_cord.places import PLACES
    from .spinal_cord.platforms import API, has_telegram
    from .spinal_cord.requests import Requests
    from .spinal_cord.telegram.chat import prepare_telegram, register_telegram
    from .spinal_cord.telegram.connect import Connection
    from .spinal_cord.telegram.setup import QUIET, STOCK
    from .spinal_cord.vrchat.setup import register_vrchat, wanted
    from .spinal_cord.whole import build_her

    settings, telegram = configure(ctx.get_config), has_telegram()
    vrchat = bool(settings.vrchat_port)
    quiet = (QUIET if telegram else {}) | (wanted() if vrchat else {})
    set_up_hermes(quiet, STOCK)
    shared = build_shared(ctx.llm, settings)
    shared.writer.register(ctx)
    if telegram:
        prepare_telegram(ctx, shared)
    else:
        give_back_forms(shared.db)

    turns = Turns(str(plugin_data_dir("vanessa")), PLACES)
    bot = Connection(shared.journal, shared.outbox)
    heart = build_heart(ctx, shared, turns, bot.jobs)
    tools = Tools(shared, turns)
    her = build_her(ctx, shared, turns, tools, hold_stream=telegram or vrchat)
    register_telegram(ctx, shared, her)
    if vrchat:
        register_vrchat(ctx, shared, her, heart.start)
    app = ApiChat(Ids(shared.db), shared, heart)
    app.register(ctx)
    memory = MemoryTools(shared, lambda: turns.message() or app.current())
    memory.register(ctx, (*PLACES, API))
    rules = read_rules(settings.work_rules)
    character = Character(turns, shared.stickers, manual(tools.schemas), rules)
    Requests(character, PLACES).register(ctx)
    shared.answers.register(ctx)
    bot.register(ctx, heart.start)
