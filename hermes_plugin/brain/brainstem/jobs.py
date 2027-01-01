"""Background jobs of the plugin, run by ``Heart``."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from hermes_constants import get_hermes_home

from ...config.settings import settings
from ...shared import Shared
from ..cingulate.free_time.next_time import NextTime
from ..cingulate.free_time.tools import FreeTools
from ..cingulate.free_time.unsaid import Unsaid
from ..cingulate.initiative.planned import Planned
from ..cingulate.initiative.runner import Initiative
from ..cingulate.initiative.situation import Situation
from ..hippocampus.sleep_tools import SleepTools
from ..hypothalamus.clock import FreeTime
from ..hypothalamus.night import Sleep
from .heart import Heart, Job
from .scope import profile_scope


def _initiative(shared: Shared, situation: Situation) -> Initiative:
    journal, posts, log = shared.journal, shared.posts, shared.inside.said
    outbox, mind, ask = shared.outbox, shared.inside.mind, shared.writer.ask
    planned = Planned(
        posts, journal, mind, situation, ask, shared.speech, outbox.address
    )
    return Initiative(journal, outbox, log, (planned.offer,), posts.chats_due)


def build_heart(ctx: Any, shared: Shared, of_channels: Iterable[Job]) -> Heart:
    db, zone = shared.db, shared.zone
    journal, outbox = shared.journal, shared.outbox
    inside = shared.inside
    situation = Situation(db, inside.said, zone)
    initiative = _initiative(shared, situation)
    unsaid, plans = Unsaid(db, outbox, inside.said), inside.plans
    jobs: list[Job] = [*of_channels, shared.album.tick, initiative.tick]
    if settings.free_time:
        FreeTools(inside, journal, unsaid, shared.speech).register(ctx)
        next_time = NextTime(plans, shared.writer.ask, zone)
        free_time = FreeTime(db, journal, outbox, unsaid, inside, next_time, situation)
        jobs.append(free_time.tick)
    if settings.reflection:
        SleepTools(db, journal, shared.archive, zone).register(ctx)
        inside.days.register(ctx)
        night = Sleep(db, journal, outbox, inside)
        jobs.append(night.tick)
    if shared.lease is not None:
        jobs.append(shared.lease.tick)
    home = get_hermes_home()
    return Heart(ctx, jobs, lambda: profile_scope(home))
