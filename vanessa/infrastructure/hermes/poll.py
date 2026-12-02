"""Wait for a Hermes run to finish, with deny-and-stop for human prompts.

The result includes a failure code when a run ends without an answer. A run
that crosses ``max_wait_seconds`` gets one final look before it is stopped,
because a poll can answer ``running`` a moment before the reply lands.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from vanessa.infrastructure.hermes.client import HermesClient
from vanessa.infrastructure.hermes.models import (
    FAILURE_BLOCKED,
    FAILURE_TIMEOUT,
    HermesRun,
    HermesUnavailableError,
)

logger = logging.getLogger(__name__)

Sleep = Callable[[float], Awaitable[None]]
Clock = Callable[[], float]


@dataclass(frozen=True, slots=True)
class HermesWaitResult:
    """The answer, or no answer plus the reason code."""

    answer: str | None = None
    failure: str = ""


@dataclass(frozen=True, slots=True)
class _Poll:
    """One wait's deadline and polling interval."""

    deadline: float
    interval: float
    sleep: Sleep
    clock: Clock


async def _stop_quietly(client: HermesClient, run_id: str) -> None:
    try:
        await client.stop_run(run_id)
    except HermesUnavailableError:
        logger.warning("hermes_stop_failed run_id=%s", run_id)


async def _last_look(
    client: HermesClient, run_id: str, poll: _Poll
) -> HermesRun | None:
    """The run may finish while the deadline poll is in flight."""
    await poll.sleep(poll.interval)
    run = await client.get_run(run_id)
    return run if run.is_terminal else None


async def _stop_run(
    client: HermesClient, run_id: str, failure: str, poll: _Poll
) -> HermesWaitResult:
    """Stop the run and report why, after one last look when time ran out."""
    if failure == FAILURE_TIMEOUT:
        late = await _last_look(client, run_id, poll)
        if late is not None:
            return _result(late)
    logger.info("hermes_run_stopped run_id=%s failure=%s", run_id, failure)
    await _stop_quietly(client, run_id)
    return HermesWaitResult(failure=failure)


async def _poll_once(
    client: HermesClient, run_id: str, poll: _Poll
) -> HermesWaitResult | None:
    """One look at the run; None means keep waiting."""
    run = await client.get_run(run_id)
    if run.is_terminal:
        return _result(run)
    now = poll.clock()
    failure = _stop_failure(run, now, poll.deadline)
    if failure:
        return await _stop_run(client, run_id, failure, poll)
    return None


async def wait_for_output(
    client: HermesClient,
    run_id: str,
    *,
    poll_seconds: float,
    max_wait_seconds: float,
    sleep: Sleep = asyncio.sleep,
    clock: Clock = time.monotonic,
) -> HermesWaitResult:
    """Poll ``run_id`` until it ends; return the answer or the failure code.

    A run that asks for approval or clarification is stopped: nobody in a
    group chat may approve actions on the owner's PC. A run past
    ``max_wait_seconds`` is stopped too.
    """
    poll = _Poll(
        deadline=clock() + max_wait_seconds,
        interval=poll_seconds,
        sleep=sleep,
        clock=clock,
    )
    while True:
        outcome = await _poll_once(client, run_id, poll)
        if outcome is not None:
            return outcome
        await sleep(poll_seconds)


def _stop_failure(run: HermesRun, now: float, deadline: float) -> str:
    """Why this poll must stop the run; empty while it should keep going."""
    if run.needs_human:
        return FAILURE_BLOCKED
    if now >= deadline:
        return FAILURE_TIMEOUT
    return ""


def _result(run: HermesRun) -> HermesWaitResult:
    if not run.is_completed or not run.output:
        logger.info("hermes_run_no_answer run_id=%s status=%s", run.run_id, run.status)
        return HermesWaitResult(failure=run.failure)
    return HermesWaitResult(answer=run.output)
