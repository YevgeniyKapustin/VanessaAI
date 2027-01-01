"""Which tool call cannot work without the VPN."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from fnmatch import fnmatchcase
from typing import Any


def _mentions(word: str, text: str) -> bool:
    return re.search(rf"(?<![\w.-]){re.escape(word)}(?![\w-])", text) is not None


def needs_vpn(names: list[str], args: Any, patterns: Iterable[str]) -> bool:
    """A pattern is a tool name (``mcp__gitlab__*``) or a word of a command."""
    work = [name for name in names if not name.startswith("vanessa_")]
    if not work:
        return False
    text = json.dumps(args, ensure_ascii=False, default=str)
    return any(
        _mentions(pattern, text) or any(fnmatchcase(name, pattern) for name in work)
        for pattern in patterns
    )
