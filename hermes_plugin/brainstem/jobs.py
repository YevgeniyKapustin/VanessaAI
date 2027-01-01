"""Background jobs of the plugin, run by ``Heart``."""

from __future__ import annotations

from typing import Any

from hermes_constants import get_hermes_home

from ..accumbens.log import InitiativeLog
from ..cingulate.free_time.next_time import NextTime
from ..cingulate.free_time.tools import FreeTools
from ..cingulate.free_time.unsaid import Unsaid
from ..cingulate.initiative.planned import Planned
from ..cingulate.initiative.runner import Initiative
from ..cingulate.initiative.situation import Situation
from ..config.settings import settings
from ..hippocampus.sleep_tools import SleepTools
from ..hypothalamus.clock import FreeTime
from ..hypothalamus.night import Sleep
from ..shared import Shared
from .heart import Heart, Job
from .scope import profile_scope


def _initiative(shared: Shared, log: InitiativeLog, situation: Situation) -> Initiative:
    journal, posts = shared.journal, shared.posts
    sources = (Planned(posts, journal, situation, shared.writer.ask).offer,)
    return Initiative(journal, shared.outbox, log, sources, posts.chats_due)


def build_heart(ctx: Any, shared: Shared) -> Heart:
    db, zone = shared.db, shared.zone
    journal, outbox = shared.journal, shared.outbox
    log = InitiativeLog(db)
    situation = Situation(db, log, zone)
    initiative = _initiative(shared, log, situation)
    unsaid, plans = Unsaid(db, outbox, log), shared.plans
    jobs: list[Job] = [shared.album.tick, initiative.tick]
    if settings.free_time:
        FreeTools(plans, journal, unsaid, zone).register(ctx)
        next_time = NextTime(plans, shared.writer.ask, zone)
        free_time = FreeTime(
            db,
            journal,
            outbox,
            unsaid,
            plans,
            shared.awaited,
            next_time,
            situation,
        )
        jobs.append(free_time.tick)
    if settings.reflection:
        SleepTools(db, journal, shared.archive, zone).register(ctx)
        jobs.append(Sleep(db, journal, outbox, zone).tick)
    if shared.lease is not None:
        jobs.append(shared.lease.tick)
    home = get_hermes_home()
    return Heart(ctx, journal, outbox, jobs, lambda: profile_scope(home))
