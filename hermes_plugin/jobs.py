"""Background jobs of the plugin, run by ``Heart``."""

from __future__ import annotations

from datetime import tzinfo
from typing import Any

from hermes_constants import get_hermes_home

from .config.settings import settings
from .db import Database
from .free_time import FreeTime, FreeTools, NextTime, Plans, Unsaid
from .heart import Heart, Job
from .initiative import (
    Initiative,
    InitiativeLog,
    Planned,
    Situation,
)
from .journal import Journal
from .llm import Writer
from .miniapp import register_door
from .outbox import Outbox
from .people import Archive
from .photos import Album
from .schedule import Posts
from .scope import profile_scope
from .sleep import Sleep, SleepTools
from .vpn import Lease


def _initiative(
    journal: Journal,
    outbox: Outbox,
    posts: Posts,
    writer: Writer,
    log: InitiativeLog,
    situation: Situation,
) -> Initiative:
    sources = (Planned(posts, journal, situation, writer.ask).offer,)
    return Initiative(journal, outbox, log, sources, posts.chats_due)


def build_heart(
    ctx: Any,
    db: Database,
    journal: Journal,
    archive: Archive,
    posts: Posts,
    outbox: Outbox,
    lease: Lease | None,
    album: Album,
    writer: Writer,
    zone: tzinfo,
) -> Heart:
    log = InitiativeLog(db)
    situation = Situation(db, log, zone)
    initiative = _initiative(journal, outbox, posts, writer, log, situation)
    unsaid, plans = Unsaid(db, outbox, log), Plans(db, zone)
    jobs: list[Job] = [album.tick, initiative.tick]
    if settings.free_time:
        FreeTools(plans, journal, unsaid, zone).register(ctx)
        next_time = NextTime(plans, writer.ask, zone)
        free_time = FreeTime(db, journal, outbox, unsaid, plans, next_time, situation)
        jobs.append(free_time.tick)
    if settings.reflection:
        SleepTools(db, journal, archive, zone).register(ctx)
        jobs.append(Sleep(db, journal, outbox, zone).tick)
    if lease is not None:
        jobs.append(lease.tick)
    register_door(ctx)
    home = get_hermes_home()
    return Heart(ctx, journal, outbox, jobs, lambda: profile_scope(home))
