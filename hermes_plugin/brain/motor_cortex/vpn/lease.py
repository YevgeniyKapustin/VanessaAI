"""Hold the tunnel only while work needs it.

The VPN may be shared with the owner's own computer, so every needless minute
costs them their connection. She closes only what she opened herself.
"""

from __future__ import annotations

import asyncio
import threading
import time
from typing import Any

from ....db import Database
from .needs import needs_vpn
from .tunnel import Tunnel

_MINE = "vpn:mine"
_MAX_MINUTES = 120
# A tool whose end was never reported must not keep the tunnel up for good.
_LONGEST_TOOL = 30 * 60
_NOT_UP = (
    "The work VPN did not come up, so this tool was not run. Say in one line that "
    "the VPN does not start. Do not retry and do not look for another way."
)
_NO_ANSWER = (
    "The work VPN is up, but its other side does not answer, so this tool was not "
    "run. Say in one line that work systems cannot be reached now. Do not retry."
)


class Lease:
    def __init__(
        self, db: Database, tunnel: Tunnel, patterns: tuple[str, ...], idle_minutes: int
    ) -> None:
        self._db = db
        self._tunnel = tunnel
        self._patterns = patterns
        self._idle = idle_minutes * 60
        self._lock = threading.Lock()
        self._busy: dict[str, float] = {}
        self._keep_until = time.monotonic() + self._idle

    def before_tool(self, names: list[str], args: Any, call_id: str) -> str | None:
        """Open the tunnel for a tool that needs it. Returns why it must not run."""
        if not needs_vpn(names, args, self._patterns):
            return None
        with self._lock:
            problem = self._open()
            if problem is None:
                self._busy[call_id] = time.monotonic()
                self._extend(self._idle)
            return problem

    def after_tool(self, call_id: str) -> None:
        with self._lock:
            if self._busy.pop(call_id, None) is not None:
                self._extend(self._idle)

    def switch_on(self, minutes: int) -> str | None:
        with self._lock:
            problem = self._open()
            self._extend(max(self._idle, min(minutes, _MAX_MINUTES) * 60))
            return problem

    def switch_off(self) -> bool:
        with self._lock:
            return self._close()

    def status(self) -> dict[str, Any]:
        up = self._tunnel.is_up()
        mine = up and bool(self._db.mark(_MINE))
        left = max(0, round((self._keep_until - time.monotonic()) / 60))
        return {
            "up": up,
            "opened_by_you": mine,
            "closes_in_minutes": left if mine else None,
        }

    async def tick(self) -> None:
        if self._db.mark(_MINE):
            await asyncio.to_thread(self._close_idle)

    def _close_idle(self) -> None:
        with self._lock:
            now = time.monotonic()
            working = any(now - start < _LONGEST_TOOL for start in self._busy.values())
            if not working and now >= self._keep_until:
                self._close()

    def _open(self) -> str | None:
        if not self._tunnel.is_up():
            if not self._tunnel.up():
                return _NOT_UP
            self._db.set_mark(_MINE, 1)
        return None if self._tunnel.answers() else _NO_ANSWER

    def _close(self) -> bool:
        if self._tunnel.is_up() and not self._tunnel.down():
            return False
        self._busy.clear()
        self._keep_until = 0.0
        self._db.set_mark(_MINE, 0)
        return True

    def _extend(self, seconds: float) -> None:
        self._keep_until = max(self._keep_until, time.monotonic() + seconds)
