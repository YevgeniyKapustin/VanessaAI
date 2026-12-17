"""Ports the gate depends on."""

from __future__ import annotations

from typing import Any, Protocol


class LLMChatCompleter(Protocol):
    async def complete(
        self,
        model: str,
        messages: list[dict[str, Any]],
        *,
        kind: str = "completion",
        **kwargs: Any,
    ) -> str: ...
