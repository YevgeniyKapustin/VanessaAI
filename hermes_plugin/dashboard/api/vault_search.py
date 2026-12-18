"""Search her notebook by name and by text, like the search pane of Obsidian."""

from __future__ import annotations

from itertools import islice
from typing import Any

from .memory import notebook_files, read_text

_FOUND = 30
_AROUND = 70


def search(query: str) -> list[dict[str, Any]]:
    needle = query.strip().lower()
    if not needle:
        return []
    hits = (_hit(name, read_text(path), needle) for name, path in notebook_files())
    return list(islice((hit for hit in hits if hit), _FOUND))


def _hit(name: str, text: str, needle: str) -> dict[str, Any] | None:
    at = text.lower().find(needle)
    if at < 0 and needle not in name.lower():
        return None
    return {"name": name, "snippet": _snippet(text, at, len(needle))}


def _snippet(text: str, at: int, size: int) -> str:
    if at < 0:
        return ""
    start, end = max(0, at - _AROUND), min(len(text), at + size + _AROUND)
    middle = " ".join(text[start:end].split())
    return ("…" if start else "") + middle + ("…" if end < len(text) else "")
