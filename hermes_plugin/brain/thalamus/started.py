"""Who began the running turn: somebody who wrote, work that is over, or she herself."""

from __future__ import annotations

from typing import Any

from gateway import session_context

# Opens the message of a turn she started herself, see `prefrontal/onward.py`.
GO_ON = "[You go on with your work]"
# The same of a thought that brought her back to a talk, see `cingulate/back.py`.
CAME_BACK = "[It came to your mind by itself]"


def running_event() -> Any:
    bound = getattr(session_context, "_SESSION_TURN_EVENT", None)
    return bound.get() if bound is not None else None


def started_by() -> int | None:
    """The message whose background work reports back in this turn.

    By now somebody may have written more: that is not what the work was for.
    """
    metadata = getattr(running_event(), "metadata", None) or {}
    return number(metadata.get("original_trigger_message_id"))


def nobody_wrote() -> bool:
    """The turn was started by Hermes or by herself, not by a message."""
    return bool(getattr(running_event(), "internal", False))


def going_on() -> str:
    """What she started this turn with, to finish her work; empty in any other."""
    return _begun_with(GO_ON)


def came_back() -> str:
    """What brought her back to this talk by itself; empty in any other turn."""
    return _begun_with(CAME_BACK)


def _begun_with(opening: str) -> str:
    text = (running_event().text or "") if nobody_wrote() else ""
    return text if opening in text else ""


def is_background_result() -> bool:
    """Work she handed over reports back; nobody wrote to her."""
    return nobody_wrote() and not (going_on() or came_back())


def number(value: str | None) -> int | None:
    text = (value or "").strip()
    return int(text) if text.lstrip("-").isdigit() else None
