"""She reads what is written before her, and so knows by name who stands there: in any
light, before any wall, and a yellow picture is no name to her."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from difflib import SequenceMatcher

import numpy as np
from PIL import Image

from vrchat.model import MODELS, opened
from vrchat.patches import patches

# The picture in which she looks for writing, and one line of it as she reads it.
_WHOLE, _LINE = (1920, 1056), (320, 48)
# What the models call the sides of a picture: of how many, how wide, how high.
_SIDES = tuple(f"p2o.DynamicDimension.{side}" for side in (0, 2, 1))
_LONG = ("DynamicDimension.0", "DynamicDimension.1", "high")
_MEAN, _SPREAD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)
# So sure a dot belongs to writing. Smaller than this, in dots, is none.
_WRITTEN, _LEAST = 0.3, (8, 3)
# The model finds only the heart of the letters: all of them go so far out, by its height.
_ROUND = 0.8
# A letter is about so many times wider than the line is high, and she reads no more lines
# at a look than this, the longest first.
_LETTER, _LINES = (0.25, 1.1), 12
# So much of a name has to be as it is known: a cursor may hide a letter.
_ALIKE = 0.7
# The same letters to the eye, in two alphabets.
_SAME = str.maketrans("аеорсухкмнтв", "aeopcyxkmhtb")


@dataclass(frozen=True)
class Written:
    """A name she has read, in parts of the width and of the height of the picture."""

    name: str
    left: float
    top: float
    right: float
    bottom: float


class Reading:
    def __init__(self) -> None:
        self._finds = opened("writing", _WHOLE, _MEAN, _SPREAD, _SIDES)
        self._reads = opened("letters", _LINE, (0.5,) * 3, (0.5,) * 3, _LONG)
        letters = MODELS / "letters.txt"
        known = letters.read_text("utf-8").split("\n") if letters.exists() else []
        self._letters = ["", *(one for one in known if one), " "]
        self.able = bool(self._finds and self._reads and known)

    def names(self, picture: Image.Image, known: Collection[str]) -> list[Written]:
        """Where one of the ``known`` is written, the largest first."""
        places = self._places(picture, {len(one) for one in known})
        read = ((self._read(picture, place), place) for place in places)
        found = [
            Written(name, *self._whole(place))
            for text, place in read
            if (name := _meant(text, known))
        ]
        return sorted(found, key=lambda one: one.top - one.bottom)

    def _places(self, picture: Image.Image, lengths: set[int]) -> list[np.ndarray]:
        sure = np.squeeze(self._finds.see(picture))
        boxes = (
            box
            for box in patches(sure > _WRITTEN)
            if any(_may_be(box[2] - box[0], box[3] - box[1], one) for one in lengths)
        )
        return sorted(boxes, key=lambda box: box[0] - box[2])[:_LINES]

    def _whole(self, box: np.ndarray) -> np.ndarray:
        more = (box[3] - box[1]) * _ROUND
        edges = box + np.array((-more, -more, more, more))
        return np.clip(edges / np.array(_WHOLE * 2), 0.0, 1.0)

    def _read(self, picture: Image.Image, box: np.ndarray) -> str:
        part = picture.crop(tuple((self._whole(box) * (picture.size * 2)).astype(int)))
        wide, high = _LINE
        fits = min(wide, max(high // 6, round(part.width * high / part.height)))
        line = Image.new("RGB", _LINE, (127, 127, 127))
        line.paste(part.resize((fits, high), Image.Resampling.BILINEAR))
        said = np.squeeze(self._reads.see(line)).argmax(1)
        new = (said != 0) & (said != np.concatenate(([0], said[:-1])))
        return "".join(self._letters[one] for one in said[new])


def _may_be(wide: float, high: float, letters: int) -> bool:
    """A line of about so many letters."""
    least, most = (letters * one * high * (1 + _ROUND) for one in _LETTER)
    return wide > _LEAST[0] and high >= _LEAST[1] and least < wide < most


def _meant(text: str, known: Collection[str]) -> str:
    """Which of the names it is; empty: none."""
    plain = _plain(text)
    alike = {one: SequenceMatcher(None, plain, _plain(one)).ratio() for one in known}
    best = max(alike, key=alike.__getitem__, default="")
    return best if alike.get(best, 0.0) > _ALIKE else ""


def _plain(text: str) -> str:
    return "".join(text.split()).lower().translate(_SAME)
