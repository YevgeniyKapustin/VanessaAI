"""The avatars she has: the game keeps a file of each one she has ever worn."""

from __future__ import annotations

import json
import re
from pathlib import Path

from vrchat.room import LOGS, hers

_WORN = LOGS / "OSC"
_ME = re.compile(r'Initialized PlayerAPI "(.+)" is local')


def avatars() -> dict[str, str]:
    """Their names and their numbers; none while the game does not know her yet."""
    log = hers()
    folder = log and _folder(log.read_text(encoding="utf-8", errors="replace"))
    if not folder:
        return {}
    told = (_told(path) for path in sorted(folder.glob("*.json")))
    return {one["name"]: one["id"] for one in told if one}


def _folder(log: str) -> Path | None:
    """Of her account: the owner's lies beside it."""
    me = _ME.search(log)
    account = me and re.search(
        rf"OnPlayerJoined {re.escape(me[1])} \((usr_[\w-]+)\)", log
    )
    return _WORN / account[1] / "Avatars" if account else None


def _told(path: Path) -> dict[str, str] | None:
    try:
        told = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return told if told.get("name") and told.get("id") else None
