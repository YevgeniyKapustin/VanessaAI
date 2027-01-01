"""The channels wired to her whole brain, and what her body can do in each.

A new one is a folder beside `telegram/` with its nerve and its body, and a line here.
An app is not among them yet: Hermes shows its answer there while it is written,
with her thought in it, so `api_chat/` still has a way of its own.
"""

from __future__ import annotations

from .body import Place
from .platforms import TELEGRAM, VRCHAT
from .telegram.place import PLACE as CHAT
from .vrchat.place import PLACE as ROOM

PLACES: dict[str, Place] = {TELEGRAM: CHAT, VRCHAT: ROOM}
