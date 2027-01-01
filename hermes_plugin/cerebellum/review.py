"""Hermes' own review of her memory and skills after a long turn.

It runs as a copy of her agent in the same chat, so the plugin's hooks fire for
it too. Its closing words are a report for Hermes, not something she said.
"""

from __future__ import annotations


def in_review() -> bool:
    from tools.skill_provenance import is_background_review

    return is_background_review()

