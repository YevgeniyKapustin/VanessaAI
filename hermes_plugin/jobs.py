"""Background jobs of the plugin, run by ``Heart``."""

from __future__ import annotations

from typing import Any

from hermes_constants import get_hermes_home

from .db import Database
from .heart import Heart, Job
from .journal import Journal
from .llm import Writer
from .outbox import Outbox
from .people import Archive, Learner
from .photos import Album
from .schedule import PostRunner, Posts
from .scope import profile_scope
from .vpn import Lease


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
) -> Heart:
    learner = Learner(db, journal, archive, writer.ask)

    jobs: list[Job] = [
        PostRunner(posts, outbox, writer.ask).tick,
        album.tick,
        learner.tick,
    ]
    if lease is not None:
        jobs.append(lease.tick)
    home = get_hermes_home()
    return Heart(ctx, journal, outbox, jobs, lambda: profile_scope(home))
