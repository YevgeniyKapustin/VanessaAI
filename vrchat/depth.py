"""How far everything before her is, in metres, and how her head is held.

A model tells the metres of every dot of the picture. The floor under her makes them sure:
she knows how high her eyes are above it, and how it lies in the picture tells how far up
or down she looks, which the game does not tell.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image

from vrchat.figures import Figure
from vrchat.model import opened

SIZE = (518, 294)
_MEAN, _SPREAD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)
# Half the height of the picture, in parts of how far off it is: 60 degrees in all.
_HALF = math.tan(math.radians(30.0))
# Every so many dots one is taken for the floor, from so far down, and not farther than so.
_EVERY, _FROM, _FARTHEST = 4, 0.35, 9.0
# Guesses at where the floor lies, out of three dots each. Its dots are so near to it, for
# each metre, and it is level: her head does not hang to one side.
_GUESSES, _FLAT = 300, 0.03
_LEVEL, _HANGS = 0.7, 0.12
# So much of what she sees below has to be floor, and her eyes come out so much too high or
# too low at most, or it is a table, a wall or a stair.
_LEAST, _OFF = 0.2, 1.5
_LOWEST = 0.3


@dataclass(frozen=True)
class Far:
    """Metres straight ahead to each dot."""

    ahead: np.ndarray
    # Degrees up from level; None: she sees no floor.
    up: float | None

    def to(self, figure: Figure) -> float:
        """Metres to somebody, along the floor."""
        rows, columns = figure.body(*self.ahead.shape)
        part = self.ahead[rows, columns]
        high, wide = self.ahead.shape
        aside = ((columns.start + columns.stop) / 2 - wide / 2) / (high / 2) * _HALF
        return float(np.median(part)) * math.hypot(1.0, aside)

    def height(self, figure: Figure) -> float:
        """Metres of them that she sees."""
        return 2 * _HALF * (figure.bottom - figure.top) * self.to(figure)


class Depth:
    def __init__(self) -> None:
        self._model = opened("far", SIZE, _MEAN, _SPREAD)
        self._chance = np.random.default_rng()

    def see(self, picture: Image.Image, height: float | None) -> Far | None:
        """``height``: of her eyes above the floor; None: she does not stand upright."""
        if self._model is None:
            return None
        told = np.squeeze(self._model.see(picture)).astype(np.float32)
        # It was taught with pictures that take in 60 degrees across, hers so many upright.
        ahead = told * picture.height / picture.width
        floor = self._floor(_spots(ahead))
        return _sure(ahead, floor, height) if floor else Far(ahead, None)

    def _floor(self, spots: np.ndarray) -> tuple[float, float] | None:
        """How far up she looks, and how high her eyes are by the model's metres."""
        if len(spots) < _GUESSES:
            return None
        three = spots[self._chance.integers(len(spots), size=(_GUESSES, 3))]
        across = np.cross(three[:, 1] - three[:, 0], three[:, 2] - three[:, 0])
        across /= np.linalg.norm(across, axis=1, keepdims=True) + 1e-9
        across *= np.where(across[:, 1:2] < 0, -1.0, 1.0)
        below = -(three[:, 0] * across).sum(1)
        flat = (across[:, 1] > _LEVEL) & (np.abs(across[:, 0]) < _HANGS)
        good = flat & (below > _LOWEST)
        if not good.any():
            return None
        lie = np.abs(spots @ across[good].T + below[good]) < _close(spots)[:, None]
        best = lie[:, np.argmax(lie.sum(0))]
        if best.mean() < _LEAST:
            return None
        return _plane(spots[best])


def _sure(ahead: np.ndarray, floor: tuple[float, float], height: float | None) -> Far:
    """Made to fit what she knows of her own height."""
    up, eyes = floor
    if height is None:
        return Far(ahead, up)
    if not 1 / _OFF < height / eyes < _OFF:
        return Far(ahead, None)
    return Far(ahead * height / eyes, up)


def _close(spots: np.ndarray) -> np.ndarray:
    return _FLAT * np.maximum(1.0, spots[:, 2])


def _plane(floor: np.ndarray) -> tuple[float, float]:
    middle = floor.mean(0)
    across = np.linalg.svd(floor - middle, full_matrices=False)[2][2]
    across = across if across[1] > 0 else -across
    return math.degrees(math.atan2(across[2], across[1])), float(-(middle @ across))


def _spots(ahead: np.ndarray) -> np.ndarray:
    """To her right, up and ahead, in metres: of what is below."""
    high, wide = ahead.shape
    rows, columns = np.mgrid[int(high * _FROM) : high : _EVERY, 0:wide:_EVERY]
    metres, one = ahead[rows, columns], high / 2 / _HALF
    right, up = (columns - wide / 2) / one, (high / 2 - rows) / one
    spots = np.stack((right * metres, up * metres, metres), -1).reshape(-1, 3)
    return spots[spots[:, 2] < _FARTHEST]
