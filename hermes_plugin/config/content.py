"""Word lists and the classifier prompt from ``gate.yaml``."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from hermes_yaml import safe_load

from .settings import settings

_DIR = Path(__file__).parent


@dataclass(frozen=True, slots=True)
class DecisionContent:
    block_consecutive_replies: bool
    noise_max_words: int
    noise_max_chars: int
    default_bot_names: tuple[str, ...]
    trigger_keywords: tuple[str, ...]
    question_words: tuple[str, ...]
    modal_verbs: tuple[str, ...]
    continuation_phrases: tuple[str, ...]
    reaction_gate_prompt: str


@dataclass(frozen=True, slots=True)
class AppContent:
    decision: DecisionContent


def load_yaml(name: str) -> dict[str, Any]:
    return safe_load((_DIR / name).read_text(encoding="utf-8")) or {}


@lru_cache(maxsize=1)
def get_content() -> AppContent:
    raw = load_yaml("gate.yaml")
    lists = {
        key: tuple(str(item) for item in raw[key])
        for key in (
            "default_bot_names",
            "trigger_keywords",
            "question_words",
            "modal_verbs",
            "continuation_phrases",
        )
    }
    return AppContent(
        decision=DecisionContent(
            block_consecutive_replies=bool(raw["block_consecutive_replies"]),
            noise_max_words=int(raw["noise_max_words"]),
            noise_max_chars=int(raw["noise_max_chars"]),
            reaction_gate_prompt=str(raw["reaction_gate_prompt"]),
            **lists,
        )
    )


def get_bot_name_aliases() -> tuple[str, ...]:
    return (*get_content().decision.default_bot_names, *settings.bot_name_aliases)


def get_trigger_keywords() -> tuple[str, ...]:
    return get_content().decision.trigger_keywords


def get_question_words() -> tuple[str, ...]:
    return get_content().decision.question_words


def get_modal_verbs() -> tuple[str, ...]:
    return get_content().decision.modal_verbs


def get_continuation_phrases() -> tuple[str, ...]:
    return get_content().decision.continuation_phrases
