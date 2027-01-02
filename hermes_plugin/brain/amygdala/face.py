"""A feeling on her face, before she has thought of it.

In a person it goes another way than a smile on purpose: from here, past the will. So
nobody asks her, and she may still mean another face, as a person does.
"""

from __future__ import annotations

from collections.abc import Callable

# By these a face is known everywhere. The model may name one in the tongue of the talk.
JOY = "joy"
_NAMES = {
    JOY: JOY,
    "anger": "anger",
    "fear": "fear",
    "surprise": "surprise",
    "scorn": "scorn",
    "радость": JOY,
    "злость": "anger",
    "гнев": "anger",
    "страх": "fear",
    "испуг": "fear",
    "удивление": "surprise",
    "презрение": "scorn",
}
_ASK = (
    ". Begin with the one word for it when it is one of these, your face shows it by "
    "itself: {names}"
)

# The feeling, and how strong it is, from 1 to 5.
type Shows = Callable[[str, int], None]


def asked(faces: tuple[str, ...]) -> str:
    """For the line on what she feels, where her body has a face that shows ``faces``."""
    names = ", ".join(f"`{name}`" for name in faces)
    return _ASK.format(names=names) if names else ""


class Face:
    def __init__(self) -> None:
        # None: she has no face anywhere now.
        self.shows: Shows | None = None

    def stirred(self, what: str, strength: int, sign: int) -> None:
        feeling = _named(what) or (JOY if sign > 0 else "")
        if self.shows and feeling:
            self.shows(feeling, strength)


def _named(what: str) -> str:
    first = what.split(maxsplit=1)[:1]
    return _NAMES.get(first[0].strip(" .,:;!—-").lower(), "") if first else ""
