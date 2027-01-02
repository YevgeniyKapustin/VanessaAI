"""What her body can do in the place of a talk, in words for her and for her voice."""

from __future__ import annotations

from pathlib import Path

from ...spinal_cord.body import Place
from .move_words import known

_TOLD, _GESTURES = (
    Path(__file__).with_name(name) for name in ("abilities.md", "gestures.md")
)


def told(place: Place, stickers: str) -> str:
    """For her rules: what she can mean to do there. ``stickers``: what she has."""
    return _has(_TOLD, place, stickers).replace("{moves}", known(place))


def gestures(place: Place, stickers: str) -> str:
    """For her voice: what goes with the words, and how it is marked."""
    text = _has(_GESTURES, place, stickers).replace("{sticker_tags}", stickers)
    return text.replace("{reactions}", " ".join(place.reactions))


def _has(path: Path, place: Place, stickers: str) -> str:
    """Only what she has there, by the first word of a paragraph."""
    reaction, sticker = bool(place.reactions), place.stickers and bool(stickers)
    has = {
        "Gestures": reaction or sticker,
        "Reaction": reaction,
        "Sticker": sticker,
        "Photo": place.pictures,
        "Buttons": place.buttons,
        "Voice": place.voice,
        "Body": bool(place.gestures),
    }
    paragraphs = path.read_text(encoding="utf-8").strip().split("\n\n")
    return "\n\n".join(item for item in paragraphs if has[item.partition(":")[0]])
