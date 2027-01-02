"""The avatar she wears: how tall she is in it, what it can show and what of it can be
switched. The game itself tells it, over HTTP (OSCQuery)."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from http.client import HTTPConnection, HTTPException
from typing import Any

from vrchat import shows as able
from vrchat.legs import HEAD
from vrchat.parts import in_words

_NETSTAT = (r"C:\Windows\System32\netstat.exe", "-ano", "-p", "TCP")
_HERE, _OK, _WAIT = "127.0.0.1:", 200, 1.0
# Of her eyes above the floor, when the game does not tell.
USUAL = 1.45
# Nobody means it: her head moves so with her own words.
_BY_ITSELF = "beat"
_SIZE = "ScaleFactor"
# What the game may both tell and take, and that is on or off.
_BOTH, _SWITCH = 3, ("T", "F")
# These are about how the avatar moves by itself, nothing that people see on her.
_INNER = ("VisemeControl", "EmotesControl", "BlinkEnable", "ON")
# And these are what she feels with: `feelers.py`, `touch.py`.
_SENSES = ("Ray_", "Touch_")
# The names are of those who made the avatar.
_MOST, _LONGEST = 24, 40


@dataclass(frozen=True)
class Avatar:
    number: str = ""
    # Of her eyes, in metres, and how many times she is larger than it is made.
    height: float = USUAL
    size: float = 1.0
    # Her head moves in any avatar, the emotes only where there are some.
    gestures: tuple[str, ...] = tuple(name for name in HEAD if name != _BY_ITSELF)
    # The feelings its face shows by itself.
    faces: tuple[str, ...] = ()
    # How she can sit and lie in it.
    poses: tuple[str, ...] = ()
    # What of it can be switched, and whether it is switched now.
    things: dict[str, bool] = field(default_factory=dict)
    # What the avatar calls each of these itself.
    called: dict[str, str] = field(default_factory=dict)


def worn(port: int) -> Avatar | None:
    """What she wears now; None when the game does not answer."""
    told = _asked(port, "/avatar")
    if told is None:
        return None
    avatar = told.get("CONTENTS", {})
    shows = avatar.get("parameters", {}).get("CONTENTS", {})
    things = dict(_things(shows)[:_MOST])
    return Avatar(
        number=str(_value(avatar, "change", "")),
        height=float(_value(avatar, "eyeheight", USUAL)),
        size=float(_value(shows, _SIZE, 1.0)),
        gestures=Avatar.gestures + able.gestures(shows),
        faces=able.faces(shows),
        poses=able.poses(shows),
        things={in_words(name): on for name, on in things.items()},
        called={in_words(name): name for name in things},
    )


def _things(shows: dict[str, Any]) -> list[tuple[str, bool]]:
    return [
        (name, bool(_value(shows, name, default=False)))
        for name, one in shows.items()
        if one.get("TYPE") in _SWITCH
        and one.get("ACCESS") == _BOTH
        and name not in _INNER
        and not name.startswith(_SENSES)
        and len(name) <= _LONGEST
    ]


def _value(told: dict[str, Any], name: str, default: Any) -> Any:
    values = told.get(name, {}).get("VALUE") or [default]
    return default if values[0] is None else values[0]


def port(pid: int) -> int | None:
    """Where that client tells it; it takes another port at each start."""
    return next((one for one in _ports(pid) if _asked(one, "/avatar")), None)


def _asked(port: int, what: str) -> dict[str, Any] | None:
    """None: there is no such thing, or it is another port of the game."""
    asked = HTTPConnection("127.0.0.1", port, timeout=_WAIT)
    try:
        asked.request("GET", what)
        answer = asked.getresponse()
        return json.load(answer) if answer.status == _OK else None
    except (OSError, HTTPException, ValueError):
        return None
    finally:
        asked.close()


def _ports(pid: int) -> list[int]:
    told = subprocess.run(  # noqa: S603 - nothing of anybody else's goes into it
        _NETSTAT, capture_output=True, text=True, check=False
    )
    lines = (line.split() for line in told.stdout.splitlines())
    return [
        int(line[1].rpartition(":")[2])
        for line in lines
        if line[-1:] == [str(pid)] and line[1].startswith(_HERE) and len(line) > 4  # noqa: PLR2004
    ]
