"""What her body can do in the place of a talk, in words for her rules."""

from __future__ import annotations

from pathlib import Path

from ..spinal_cord.body import Place

_TEXT = Path(__file__).with_name("abilities.md")


def told(place: Place, stickers: str) -> str:
    """Only what she has there. ``stickers``: the ones to choose from."""
    # By the first word of a paragraph.
    has = {
        "Reaction": bool(place.reactions),
        "Sticker": place.stickers and bool(stickers),
        "Photo": place.pictures,
        "Buttons": place.buttons,
        "Voice": place.voice,
    }
    paragraphs = _TEXT.read_text(encoding="utf-8").strip().split("\n\n")
    kept = [item for item in paragraphs if has[item.partition(":")[0]]]
    text = "\n\n".join(kept).replace("{sticker_tags}", stickers)
    return text.replace("{reactions}", " ".join(place.reactions))
