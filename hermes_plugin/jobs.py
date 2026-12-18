"""Background jobs of the plugin, run by ``Heart``."""

from __future__ import annotations

from datetime import tzinfo
from typing import Any

from hermes_constants import get_hermes_home

from .db import Database
from .free_time import FreeTime, FreeTools, Plans, Unsaid
from .heart import Heart, Job
from .initiative import (
    FollowUp,
    Initiative,
    InitiativeLog,
    Planned,
    Rethink,
    Situation,
    Threads,
)
from .journal import Journal
from .llm import Writer
from .outbox import Outbox
from .people import Archive, Learner
from .photos import Album
from .schedule import Posts
from .scope import profile_scope
from .vpn import Lease


def _initiative(
    db: Database,
    journal: Journal,
    archive: Archive,
    outbox: Outbox,
    posts: Posts,
    writer: Writer,
    threads: Threads,
    zone: tzinfo,
) -> Initiative:
    log = InitiativeLog(db)
    situation = Situation(db, log, zone)
    sources = (
        Planned(posts, journal, situation, writer.ask).offer,
        FollowUp(threads, journal, archive, situation, writer.ask).offer,
        Rethink(db, journal, situation, writer.ask).offer,
    )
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
    threads = Threads(db, zone)
    learner = Learner(db, journal, archive, writer.ask, threads)
    initiative = _initiative(db, journal, archive, outbox, posts, writer, threads, zone)
    unsaid, plans = Unsaid(db, outbox, InitiativeLog(db)), Plans(db, zone)
    free_time = FreeTime(db, journal, unsaid, plans, zone)
    FreeTools(plans, journal, unsaid, zone).register(ctx)

    jobs: list[Job] = [
        album.tick,
        learner.tick,
        initiative.tick,
        free_time.tick,
    ]
    if lease is not None:
        jobs.append(lease.tick)
    home = get_hermes_home()
    return Heart(ctx, journal, outbox, jobs, lambda: profile_scope(home))
