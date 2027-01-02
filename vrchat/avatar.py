"""What the avatar she wears can show: the game itself tells it, over HTTP (OSCQuery)."""

from __future__ import annotations

import subprocess
from http.client import HTTPConnection, HTTPException

from vrchat.legs import EMOTES, HEAD

_NETSTAT = (r"C:\Windows\System32\netstat.exe", "-ano", "-p", "TCP")
_EMOTE = "/avatar/parameters/VRCEmote"
_HERE, _OK, _WAIT = "127.0.0.1:", 200, 1.0
# Nobody means it: her head moves so with her own words.
_BY_ITSELF = "beat"


def gestures(pid: int) -> list[str]:
    """Her head moves in any avatar, the emotes only where there are some."""
    emotes = any(_has_emotes(port) for port in _ports(pid))
    return [name for name in HEAD if name != _BY_ITSELF] + (
        list(EMOTES) if emotes else []
    )


def _has_emotes(port: int) -> bool:
    asked = HTTPConnection("127.0.0.1", port, timeout=_WAIT)
    try:
        asked.request("GET", _EMOTE)
        return asked.getresponse().status == _OK
    except (OSError, HTTPException):
        return False
    finally:
        asked.close()


def _ports(pid: int) -> list[int]:
    """Where that client listens; it takes other ports at each start."""
    told = subprocess.run(  # noqa: S603 - nothing of anybody else's goes into it
        _NETSTAT, capture_output=True, text=True, check=False
    )
    lines = (line.split() for line in told.stdout.splitlines())
    return [
        int(line[1].rpartition(":")[2])
        for line in lines
        if line[-1:] == [str(pid)] and line[1].startswith(_HERE) and len(line) > 4  # noqa: PLR2004
    ]
