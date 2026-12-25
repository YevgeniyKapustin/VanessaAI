"""Put Vanessa's identity at the head of the system prompt."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..config.settings import settings

_DIR = Path(__file__).parent
_UNNAMED_OWNER = "the person who installed you"
_STOCK_OPENING = "You are Hermes Agent"
# Hermes asks its model to greet the first person ever and to mention /help.
_INTRO = re.compile(
    r"\s*\[System note: This is the user's very first message ever\..*\]\s*$", re.DOTALL
)


def identity(
    chat: str = "", *, sticker_tags: str = "", manual: str = "", work: str = ""
) -> str:
    """``chat``: the file with the rules of this kind of chat; none, only she is."""
    owner = " / ".join(settings.owner_names) or _UNNAMED_OWNER
    persona = Path(settings.persona) if settings.persona else _DIR / "persona.md"
    texts = (persona, *([_DIR / f"{chat}.md"] if chat else []))
    # She may rewrite them: a new version of a file is a new prompt, without a
    # restart (`scripts/self_deploy.sh` counts on it).
    changed = tuple(path.stat().st_mtime_ns for path in texts)
    return _identity(texts, changed, owner, sticker_tags, manual, work)


@lru_cache(maxsize=8)
def _identity(
    texts: tuple[Path, ...],
    changed: tuple[int, ...],
    owner: str,
    sticker_tags: str,
    manual: str,
    work_rules: str,
) -> str:
    del changed
    persona, *rules = (path.read_text(encoding="utf-8").strip() for path in texts)
    persona = persona.replace("{owner}", owner)
    if not rules:
        return persona
    text = rules[0] if sticker_tags else _without_stickers(rules[0])
    for name, value in (
        ("sticker_tags", sticker_tags),
        ("manual", manual),
        ("work_rules", work_rules),
    ):
        text = text.replace(f"{{{name}}}", value)
    return f"{persona}\n\n{text}"


def _without_stickers(rules: str) -> str:
    paragraphs = rules.split("\n\n")
    return "\n\n".join(item for item in paragraphs if "{sticker_tags}" not in item)


def _with_identity(text: str, block: str) -> str:
    """Her identity first; the stock Hermes one-paragraph persona goes away."""
    if text.startswith(block):
        return text
    if text.startswith(_STOCK_OPENING):
        text = text.partition("\n")[2].lstrip()
    return f"{block}\n\n{text}" if text else block


def _rewrite(system: Any, block: str) -> Any:
    if isinstance(system, str):
        return _with_identity(system, block)
    if isinstance(system, list) and system and isinstance(system[0], dict):
        first = {
            **system[0],
            "text": _with_identity(system[0].get("text") or "", block),
        }
        return [first, *system[1:]]
    return system


def _with_system(messages: list[dict[str, Any]], block: str) -> list[dict[str, Any]]:
    first = messages[0]
    if first.get("role") not in ("system", "developer"):
        return [{"role": "system", "content": block}, *messages]
    return [{**first, "content": _rewrite(first.get("content"), block)}, *messages[1:]]


def apply_identity(request: dict[str, Any], block: str) -> dict[str, Any]:
    """Every provider shape Hermes sends: chat messages, Anthropic, Responses."""
    for key in ("system", "instructions"):
        if request.get(key):
            return {**request, key: _rewrite(request[key], block)}
    if not request.get("messages"):
        return request
    return {**request, "messages": _with_system(request["messages"], block)}


def with_rules(request: dict[str, Any], rules: str) -> dict[str, Any]:
    """The rules after the system prompt of a background worker."""
    messages = request.get("messages") or []
    if not rules or not messages or not isinstance(messages[0].get("content"), str):
        return request
    first = messages[0]
    if first.get("role") not in ("system", "developer") or rules in first["content"]:
        return request
    head = {**first, "content": f"{first['content']}\n\n{rules}"}
    return {**request, "messages": [head, *messages[1:]]}


def without_intro(request: dict[str, Any]) -> dict[str, Any]:
    """She joins a talk that is already going on: no introduction."""
    messages = request.get("messages") or []
    if not any(_INTRO.search(str(item.get("content") or "")) for item in messages):
        return request
    return {**request, "messages": [_cut_intro(item) for item in messages]}


def _cut_intro(message: dict[str, Any]) -> dict[str, Any]:
    content = message.get("content")
    if isinstance(content, str):
        return {**message, "content": _INTRO.sub("", content)}
    if not isinstance(content, list):
        return message
    parts = [
        {**part, "text": _INTRO.sub("", part["text"])}
        if isinstance(part, dict) and isinstance(part.get("text"), str)
        else part
        for part in content
    ]
    return {**message, "content": parts}
