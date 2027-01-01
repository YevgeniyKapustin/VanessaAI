"""What her running turn is busy with, for the quick look meanwhile.

When someone writes in that chat during a long turn, her quick look sees this
note and decides whether the turn takes the message up.
"""

from __future__ import annotations

import sys
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any

from gateway.session_context import get_session_env

from ..spinal_cord.inbound import Inbound

_SHELF = "vanessa_work"
_MAX_JOBS = 256
_STEPS = 6
_HINT = 80
# Without it she answers at the end of the work or stops the work to answer.
_MEANWHILE = (
    "[This was written in the chat just now, in the middle of your work. Your answer "
    "to it goes there at once with `vanessa_meanwhile`, and the work goes on.]"
)


@dataclass(slots=True)
class Job:
    asked: str
    started: float = field(default_factory=time.monotonic)
    steps: deque[str] = field(default_factory=lambda: deque(maxlen=_STEPS))
    # What she named as left at its end, and the turn that began with (`onward.py`).
    left: str = ""
    ended: bool = False
    onward: str = ""


def _jobs() -> OrderedDict[str, Job]:
    """Kept across a plugin reload, as the turns are."""
    shelf = sys.modules.setdefault(_SHELF, ModuleType(_SHELF))
    return vars(shelf).setdefault("jobs", OrderedDict())


def step_line(tool_name: str, args: Any) -> str:
    """One tool call of hers in a line."""
    hint = _hint(args)
    return f"{tool_name}: {hint}" if hint else tool_name


def _hint(args: Any) -> str:
    """The first text argument of a tool call, its first line."""
    values = args.values() if isinstance(args, dict) else []
    text = next((value for value in values if isinstance(value, str)), "")
    line = text.strip().splitlines()[0] if text.strip() else ""
    return line[:_HINT]


def _running_key(gateway: Any, source: Any) -> str | None:
    """The session key of this chat while an agent runs in it.

    The key, not the session id: a long turn may compress its history, and
    Hermes gives it a new session id then.
    """
    from gateway.run import _AGENT_PENDING_SENTINEL

    key_for = getattr(gateway, "_session_key_for_source", None)
    key = key_for(source) if key_for else None
    agent = (getattr(gateway, "_running_agents", None) or {}).get(key)
    if agent is None or agent is _AGENT_PENDING_SENTINEL:
        return None
    return key


def noted(event: Any, said: str | None, work: str | None) -> str:
    """The message as it comes to her turn, with what she already said to it.

    Hermes puts a plain text into the turn that runs; a picture waits for its end.
    """
    text = event.text or ""
    if said:
        return f"{text}\n\n[You already wrote in the chat: {said}]"
    return f"{text}\n\n{_MEANWHILE}" if work and not event.media_urls else text


class Work:
    def __init__(self) -> None:
        self._jobs = _jobs()

    def begin(self, messages: list[Inbound]) -> None:
        """A turn of hers starts in a chat."""
        key = get_session_env("HERMES_SESSION_KEY")
        if not key:
            return
        asked = "\n".join(f"{m.sender_name}: {m.text[:300]}" for m in messages)
        self._jobs[key] = Job(asked)
        self._jobs.move_to_end(key)
        while len(self._jobs) > _MAX_JOBS:
            self._jobs.popitem(last=False)

    def step(self, tool_name: str, args: Any) -> None:
        job = self.latest()
        if job is not None:
            job.steps.append(step_line(tool_name, args))

    def leave(self, left: str) -> None:
        """What of this turn's work she goes on with after her words."""
        job = self.latest()
        if job is not None:
            job.left = left

    def latest(self) -> Job | None:
        """Her last turn in the calling chat, running or just ended."""
        return self._jobs.get(get_session_env("HERMES_SESSION_KEY"))

    def is_late(self, onward: str) -> bool:
        """A turn to go on with older work waited behind another turn of hers.

        That one saw the same talk and named itself what is left. ``onward``: what
        the turn began with, empty when it is not such a turn.
        """
        job = self.latest()
        if not onward or job is None or not job.ended:
            return False
        return not job.onward or job.onward not in onward

    def busy(self, gateway: Any, source: Any) -> str | None:
        """A note on her running turn in this chat; None when she is free."""
        job = self._jobs.get(_running_key(gateway, source) or "")
        if job is None:
            return None
        minutes = int((time.monotonic() - job.started) // 60)
        steps = "\n".join(job.steps) or "none yet"
        return (
            f"Asked:\n{job.asked or 'background work'}\n"
            f"Working for {minutes} min. Last steps:\n{steps}"
        )
