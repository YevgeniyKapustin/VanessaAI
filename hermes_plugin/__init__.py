"""Vanessa as a Hermes plugin: install it and the gateway's bot becomes her."""

from __future__ import annotations

import logging
import sys
from typing import Any

logger = logging.getLogger(__name__)


def _prepare_hermes(owner_ids: frozenset[int]) -> None:
    from .bootstrap import (
        quiet_hermes,
        quiet_plugin_update_notice,
        use_owner_chat_as_home,
    )

    # A cron or CLI process has no chats to police: the owner is only needed
    # in the gateway, where guests write to her.
    if not owner_ids and "gateway.run" in sys.modules:
        logger.warning("no owner: set TELEGRAM_ALLOWED_USERS or the owner_ids setting")
    quiet_hermes()
    quiet_plugin_update_notice()
    use_owner_chat_as_home(owner_ids)


def register(ctx: Any) -> None:
    from hermes_constants import get_hermes_home
    from plugins.plugin_storage import plugin_data_dir, plugin_db

    from .answers import Answers
    from .app import Vanessa
    from .audit import seed_audit
    from .bootstrap import read_rules
    from .chips import register as register_chips
    from .config.settings import configure
    from .db import Database
    from .decision.alarm import Alarm
    from .decision.look import Look
    from .decision.onward import Onward
    from .diary import Diary
    from .gate import Gate
    from .jobs import build_heart
    from .journal import Journal
    from .llm import Writer
    from .outbox import Outbox
    from .people import Archive
    from .photos import Album
    from .prompt import Talk, TurnContext
    from .schedule import Posts
    from .tool_schemas import manual
    from .tools import Tools
    from .turns import Turns
    from .vpn import build_lease
    from .waiting import Waiting
    from .zone import chat_zone

    settings = configure(ctx.get_config)
    _prepare_hermes(settings.owner_ids)

    db = Database(plugin_db("vanessa"))
    zone = chat_zone(settings.timezone)
    journal, archive, posts = Journal(db), Archive(db), Posts(db, zone)
    owner = min(settings.owner_ids, default=0)
    seed_audit(db, posts, owner, get_hermes_home(), plugin_data_dir("vanessa"))
    writer = Writer(ctx.llm)
    album = Album(db, plugin_data_dir("vanessa") / "photos", writer.describe)
    answers = Answers(db)
    turns, outbox = Turns(str(plugin_data_dir("vanessa"))), Outbox(journal)

    diary = Diary(zone)
    context = TurnContext(journal, Talk(db, journal), archive, zone, album, diary)
    gate = Gate(journal, archive, Look(ctx.llm, context, Alarm(outbox.post, owner)))
    lease = build_lease(db)
    tools = Tools(turns, journal, archive, posts, outbox, diary, lease)
    tools.register(ctx)
    Vanessa(
        turns,
        journal,
        gate,
        context,
        album,
        answers,
        manual(tools.schemas),
        lease,
        read_rules(settings.work_rules),
    ).register(ctx)
    answers.register(ctx)
    Waiting(turns, journal).register(ctx)
    build_heart(
        ctx, db, journal, archive, posts, outbox, lease, album, writer, zone
    ).register()
    register_chips(ctx)
    Onward(ctx, turns, context, answers).register()
