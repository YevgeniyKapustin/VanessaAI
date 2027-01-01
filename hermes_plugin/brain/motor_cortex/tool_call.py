"""How a tool of hers runs: in the talk it was called from, the answer as JSON."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any


class ToolError(ValueError):
    """Told to the model as the tool result."""


def in_talk[T](
    handler: Callable[[T, dict[str, Any]], Any], here: Callable[[], T | None]
) -> Callable[..., str]:
    """``here``: the talk of the calling turn, None when there is none."""

    def run(args: dict[str, Any], **_: Any) -> str:
        talk = here()
        if talk is None:
            return json.dumps({"error": "does not work in this chat"})
        try:
            result = handler(talk, args or {})
        except ValueError as exc:  # ToolError, ScheduleError, bad numbers
            result = {"error": str(exc)}
        return json.dumps(result, ensure_ascii=False)

    return run
