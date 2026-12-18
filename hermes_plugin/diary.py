"""Her diary: a page a day in the vault, and what is on her mind from it.

A person carries the mood of the day from one talk to the next. She does it
with her diary: the end of her latest page is with her in every talk, and she
may add a line to today's page whenever something stays with her.
"""

from __future__ import annotations

import os
from datetime import datetime, tzinfo
from html import escape
from pathlib import Path

from hermes_constants import get_hermes_home

_VAULT_KEY = "OBSIDIAN_VAULT_PATH"
_FOLDER = "Дневник"
# How much of the latest page she keeps in mind, and how long one line may be.
_TAIL = 800
_LINE = 300


def _vault() -> Path | None:
    """The profile's own .env first: process environment may be another profile's."""
    value = _from_env_file() or os.environ.get(_VAULT_KEY, "")
    path = Path(value).expanduser() if value else None
    return path if path and path.is_dir() else None


def _from_env_file() -> str:
    env = Path(get_hermes_home()) / ".env"
    if not env.is_file():
        return ""
    for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == _VAULT_KEY:
            return value.strip().strip("\"'")
    return ""


class Diary:
    def __init__(self, zone: tzinfo) -> None:
        self._zone = zone

    def on_mind(self) -> str:
        """The end of her latest page, as she wrote it."""
        page = self._latest()
        if page is None:
            return ""
        text = page.read_text(encoding="utf-8", errors="replace").strip()
        if len(text) > _TAIL:
            text = "…" + text[-_TAIL:]
        return (
            f'<on_your_mind page="{page.stem}">\nThe end of your diary, your own '
            f"words: what is on your mind and how you are.\n{escape(text)}\n"
            "</on_your_mind>"
        )

    def write(self, text: str) -> bool:
        """Adds one line to today's page."""
        line = " ".join(text.split())[:_LINE]
        folder = self._folder()
        if not line or folder is None:
            return False
        folder.mkdir(exist_ok=True)
        now = datetime.now(self._zone)
        page = folder / f"{now:%Y-%m-%d}.md"
        head = "" if page.exists() else f"# {now:%Y-%m-%d}\n\n"
        with page.open("a", encoding="utf-8") as out:
            out.write(f"{head}- {now:%H:%M} {line}\n")
        return True

    def _folder(self) -> Path | None:
        vault = _vault()
        return vault / _FOLDER if vault else None

    def _latest(self) -> Path | None:
        folder = self._folder()
        if folder is None or not folder.is_dir():
            return None
        pages = sorted(folder.glob("????-??-??.md"))
        return pages[-1] if pages else None
