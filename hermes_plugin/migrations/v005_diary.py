"""Her old diary pages become her days.

The pages are only read. A day she already remembers stays as it is. No vault
or no pages is nothing to move, never a failed start.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from hermes_constants import get_default_hermes_root, get_hermes_home

logger = logging.getLogger(__name__)

_VAULT_KEY = "OBSIDIAN_VAULT_PATH"
# A day comes back to her line by line, and only so much of a line is shown.
_LINE = 240
_FRONT = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)


def _from_env_file(home: Path) -> str:
    env = home / ".env"
    if not env.is_file():
        return ""
    for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == _VAULT_KEY:
            return value.strip().strip("\"'")
    return ""


def _folder() -> Path | None:
    """The diary in the vault of this very profile."""
    home = Path(get_hermes_home())
    value = _from_env_file(home)
    # The process environment is the main profile's, not that of another one.
    if not value and home.resolve() == Path(get_default_hermes_root()).resolve():
        value = os.environ.get(_VAULT_KEY, "")
    folder = Path(value).expanduser() / "Diary" if value else None
    return folder if folder and folder.is_dir() else None


def _pieces(paragraph: str) -> list[str]:
    """A long paragraph by sentences, so that none of it is lost."""
    lines = [""]
    for sentence in re.split(r"(?<=[.!?…])\s+", paragraph):
        joined = f"{lines[-1]} {sentence}".strip()
        if lines[-1] and len(joined) > _LINE:
            lines.append(sentence)
        else:
            lines[-1] = joined
    return lines


def _what(page: Path) -> str:
    text = page.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
    kept = [
        line.strip()
        for line in _FRONT.sub("", text).splitlines()
        if line.strip() and not line.startswith("#")
    ]
    return "\n".join(piece for line in kept for piece in _pieces(line))


def _day(page: Path) -> tuple[str, str, float] | None:
    """None for a page with no date, no words or no way to read it."""
    try:
        at = datetime.fromisoformat(page.stem).timestamp()
        what = _what(page)
    except (OSError, ValueError):
        logger.warning("diary page not moved: %s", page.name, exc_info=True)
        return None
    return (page.stem, what, at) if what else None


def _days() -> list[tuple[str, str, float]]:
    try:
        folder = _folder()
        pages = sorted(folder.glob("????-??-??.md")) if folder else []
    except OSError:
        logger.warning("the diary is not moved: no way to read it", exc_info=True)
        return []
    return [day for page in pages if (day := _day(page))]


def upgrade(connection: sqlite3.Connection) -> None:
    connection.executemany("INSERT OR IGNORE INTO days VALUES (?, ?, ?)", _days())
