"""Vanessa as a Hermes plugin: install it and the gateway's bot becomes her."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def register(ctx: Any) -> None:
    from hermes_constants import get_hermes_home
    from plugins.plugin_storage import plugin_data_dir, plugin_db

    from .app import Vanessa
    from .audit import seed_audit
    from .bootstrap import (
        quiet_hermes,
        read_rules,
        use_owner_chat_as_home,
    )
    from .config.settings import configure
    from .db import Database
    from .gate import Gate
    from .humor.memes import Memes
    from .ignored import IgnoreList
    from .jobs import build_heart
    from .journal import Journal
    from .llm import HostCompleter, Writer
    from .outbox import Outbox
    from .people import Archive
    from .photos import Album
    from .prompt import TurnContext
    from .schedule import Posts
    from .tool_schemas import manual
    from .tools import Tools
    from .turns import Turns
    from .vpn import build_lease
    from .zone import chat_zone

    settings = configure(ctx.get_config)
    if not settings.owner_ids:
        logger.warning("no owner: set TELEGRAM_ALLOWED_USERS or the owner_ids setting")
    quiet_hermes()
    use_owner_chat_as_home(settings.owner_ids)

    db = Database(plugin_db("vanessa"))
    zone = chat_zone(settings.timezone)
    journal, archive, posts = Journal(db), Archive(db), Posts(db, zone)
    owner = min(settings.owner_ids, default=0)
    seed_audit(db, posts, owner, get_hermes_home(), plugin_data_dir("vanessa"))
    writer = Writer(ctx.llm)
    album = Album(db, plugin_data_dir("vanessa") / "photos", writer.describe)
    turns, outbox = Turns(str(plugin_data_dir("vanessa"))), Outbox(journal)

    gate = Gate(journal, archive, HostCompleter(ctx.llm), IgnoreList(db))
    context = TurnContext(journal, archive, Memes(), zone, album)
    lease = build_lease(db)
    tools = Tools(turns, journal, archive, posts, outbox, lease)
    tools.register(ctx)
    Vanessa(
        turns,
        journal,
        gate,
        context,
        album,
        manual(tools.schemas),
        lease,
        read_rules(settings.work_rules),
    ).register(ctx)
    build_heart(
        ctx, db, journal, archive, posts, outbox, lease, album, writer, zone
    ).register()
    logger.info("loaded %s", _version())


def _version() -> str:
    from pathlib import Path

    stamp = Path(__file__).with_name("VERSION")
    return stamp.read_text(encoding="utf-8").strip() if stamp.exists() else "dev"
