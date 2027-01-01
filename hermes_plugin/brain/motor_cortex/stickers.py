"""The stickers she has; which one and when is her choice."""

from __future__ import annotations

from typing import Any

from ...config.content import load_yaml
from ...config.settings import settings


class Stickers:
    def __init__(self) -> None:
        raw = load_yaml("stickers.yaml")
        self._catalog: dict[str, dict[str, Any]] = raw["stickers"]
        self._aliases: dict[str, str] = raw["aliases"]

    def tags(self) -> str:
        """Empty when she has none: then she never hears of them."""
        if not settings.stickers:
            return ""
        return "; ".join(
            f"{tag} ({item['description']})" for tag, item in self._catalog.items()
        )

    def pick(self, tag: str | None) -> str | None:
        """The sticker of the pack she chose, or None."""
        if not settings.stickers:
            return None
        name = (tag or "").lower()
        name = self._aliases.get(name, name)
        return name if name in self._catalog else None
