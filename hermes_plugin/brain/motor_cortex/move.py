"""One thing she means her body to do."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Move:
    # How her body calls it.
    how: str
    # Whom or what it is to.
    to: str = ""
    manner: str = ""
    more: dict[str, Any] = field(default_factory=dict)
