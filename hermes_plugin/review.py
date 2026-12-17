"""Hermes' own review of her memory and skills after a long turn.

It runs as a copy of her agent in the same chat, so the plugin's hooks fire for
it too. Its closing words are a report for Hermes, not something she said.
"""

from __future__ import annotations

_SAVING_TOOLS = frozenset({"memory", "skill_manage"})


def in_review() -> bool:
    from tools.skill_provenance import is_background_review

    return is_background_review()


def has_saved(tool_name: str, status: str) -> bool:
    """The review has just changed her memory or a skill."""
    return tool_name in _SAVING_TOOLS and status == "ok" and in_review()
