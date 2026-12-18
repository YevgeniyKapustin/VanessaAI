"""Background jobs of the plugin, run by ``Heart``."""

from __future__ import annotations

from datetime import tzinfo
from typing import Any

from hermes_constants import get_hermes_home

from .db import Database
from .heart import Heart, Job
from .initiative import (
    Budget,
    FollowUp,
    Initiative,
    InitiativeLog,
    Rethink,
    Threads,
)
from .journal import Journal
from .llm import Writer
from .outbox import Outbox
from .people import Archive, Learner
from .photos import Album
from .schedule import PostRunner, Posts
from .scope import profile_scope
from .vpn import Lease


def _initiative(
    db: Database,
    journal: Journal,
    archive: Archive,
    outbox: Outbox,
    writer: Writer,
    threads: Threads,
    zone: tzinfo,
) -> Initiative:
    log = InitiativeLog(db)
    sources = (
        FollowUp(threads, journal, archive, writer.ask).offer,
        Rethink(db, journal, writer.ask).offer,
    )
    budget = Budget(db, log, zone)
    return Initiative(journal, outbox, budget, log, sources)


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
    initiative = _initiative(db, journal, archive, outbox, writer, threads, zone)

    jobs: list[Job] = [
        PostRunner(posts, outbox, writer.ask).tick,
        album.tick,
        learner.tick,
        initiative.tick,
    ]
    if lease is not None:
        jobs.append(lease.tick)
    home = get_hermes_home()
    return Heart(ctx, journal, outbox, jobs, lambda: profile_scope(home))
