"""One WireGuard tunnel of the host, driven by ``wg-quick``."""

from __future__ import annotations

import logging
import subprocess
import time
from pathlib import Path

logger = logging.getLogger(__name__)

_COMMAND_TIMEOUT = 12.0
_ANSWER_TIMEOUT = 8.0
_POLL_SECONDS = 0.5
# WireGuard renews a live session every two minutes.
_FRESH_SECONDS = 180


def _run(*command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed binaries, the profile is a setting
        command, capture_output=True, text=True, timeout=_COMMAND_TIMEOUT, check=False
    )


class Tunnel:
    """``profile`` is what ``wg-quick`` takes: a name or a path to its file."""

    def __init__(self, profile: str) -> None:
        self._profile = profile
        self._interface = Path(profile).stem

    def is_up(self) -> bool:
        return self._peers() is not None

    def up(self) -> bool:
        return self._switch("up")

    def down(self) -> bool:
        return self._switch("down")

    def answers(self) -> bool:
        """Whether the other side is there; waits a little for a new tunnel."""
        deadline = time.monotonic() + _ANSWER_TIMEOUT
        while not self._fresh():
            if time.monotonic() > deadline:
                return False
            time.sleep(_POLL_SECONDS)
        return True

    def _fresh(self) -> bool:
        stamps = [int(line.split()[-1]) for line in self._peers() or []]
        return any(time.time() - stamp < _FRESH_SECONDS for stamp in stamps)

    def _peers(self) -> list[str] | None:
        """A line per peer with its last handshake; None when the tunnel is down."""
        try:
            result = _run("wg", "show", self._interface, "latest-handshakes")
        except (OSError, subprocess.TimeoutExpired):
            return None
        return result.stdout.splitlines() if result.returncode == 0 else None

    def _switch(self, action: str) -> bool:
        try:
            result = _run("wg-quick", action, self._profile)
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.warning("vpn %s failed: %s", action, type(exc).__name__)
            return False
        if result.returncode:
            last = (result.stderr.strip().splitlines() or ["no output"])[-1]
            logger.warning("vpn %s failed: %s", action, last)
        else:
            logger.info("vpn %s", action)
        return result.returncode == 0
