"""Background jobs of the plugin, run by ``Heart``."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from hermes_constants import get_hermes_home

from ...config.settings import settings
from ...shared import Shared
from ..broca.unsaid import Unsaid
from ..cingulate.back import Back
from ..cingulate.initiative.planned import Planned
from ..cingulate.initiative.runner import Initiative
from ..cingulate.initiative.situation import Situation
from ..cingulate.own_turn import OwnTurn
from ..cingulate.thinking import Thinking
from ..cingulate.wandering import Wandering
from ..hippocampus.sleep_tools import SleepTools
from ..hypothalamus.night import Sleep
from ..motor_cortex.own_tools import OwnTools
from ..thalamus.turns import Turns
from .heart import Heart, Job
from .scope import profile_scope


def _initiative(shared: Shared, situation: Situation) -> Initiative:
    journal, posts, log = shared.journal, shared.posts, shared.inside.said
    outbox, mind, ask = shared.outbox, shared.inside.mind, shared.writer.ask
    planned = Planned(
        posts, journal, mind, situation, ask, shared.speech, outbox.address
    )
    return Initiative(journal, outbox, log, (planned.offer,), posts.chats_due)


def _thinking(ctx: Any, shared: Shared, situation: Situation, turns: Turns) -> Thinking:
    """Her life by herself, and the tools she has in it."""
    db, journal, inside = shared.db, shared.journal, shared.inside
    unsaid = Unsaid(db, shared.outbox, inside.said)
    OwnTools(inside, journal, unsaid, shared.speech).register(ctx)
    own = OwnTurn(db, journal, inside, shared.recall, situation)
    own.register(ctx)
    back = Back(ctx, turns, shared.outbox, inside.stream, shared.answers)
    back.register()
    wandering = Wandering(db, journal, inside.mind, inside.stream, shared.zone)
    return Thinking(db, shared.outbox, unsaid, inside, wandering, own, back, ctx.llm)


def build_heart(
    ctx: Any, shared: Shared, turns: Turns, of_channels: Iterable[Job]
) -> Heart:
    db, zone = shared.db, shared.zone
    journal, inside = shared.journal, shared.inside
    situation = Situation(db, inside.said, zone)
    initiative = _initiative(shared, situation)
    night = Sleep(db, journal, shared.outbox, inside)
    # Sleep first: nothing of hers begins on a beat where she falls asleep.
    jobs: list[Job] = [*of_channels, shared.standstill.tick, shared.album.tick]
    jobs += [initiative.tick, night.tick]
    if settings.activity:
        jobs.append(_thinking(ctx, shared, situation, turns).tick)
    if settings.reflection:
        SleepTools(db, journal, shared.archive, zone).register(ctx)
        inside.days.register(ctx)
    if shared.lease is not None:
        jobs.append(shared.lease.tick)
    home = get_hermes_home()
    return Heart(ctx, jobs, lambda: profile_scope(home))
