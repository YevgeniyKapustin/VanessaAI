"""Hermes puts a notice of its own in the place of an answer that never came.

Nothing was thought then, so there is nothing to say: her voice would make words of
the notice and tell that a thing is done. It goes to the chat as Hermes wrote it.
"""

from __future__ import annotations

from typing import Any


class Notices:
    def __init__(self) -> None:
        # Sessions whose last request to the model failed.
        self._failed: set[str] = set()

    def register(self, ctx: Any) -> None:
        ctx.register_hook("api_request_error", self._on_error)
        ctx.register_hook("post_api_request", self._on_answer)

    def _on_error(self, session_id: str = "", **_: Any) -> None:
        self._failed.add(session_id)

    def _on_answer(self, session_id: str = "", **_: Any) -> None:
        """A request tried again and answered is no failure."""
        self._failed.discard(session_id)

    def holds(self, session_id: str, text: str) -> bool:
        """The text in the place of her answer is not hers."""
        from agent.turn_explainers import is_turn_explainer_reply

        if session_id in self._failed:
            self._failed.discard(session_id)
            return True
        return is_turn_explainer_reply(text)
