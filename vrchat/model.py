"""A ready model of her sight, on the video card of this computer: no request to anybody.

Without the models (``python -m vrchat.fetch`` brings them) she still knows a friend by
the plate above their head, as before.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from PIL import Image

try:
    import onnxruntime as ort
except ImportError:
    ort = None

logger = logging.getLogger(__name__)

MODELS = Path(__file__).with_name("models")
# The strong card: the one in the processor is slower, and its numbers came out wrong.
_CARD = (
    "DmlExecutionProvider",
    {"performance_preference": "high_performance", "device_filter": "gpu"},
)
_ONLY_ERRORS, _WHITE = 3, 255.0


class Model:
    def __init__(
        self,
        path: Path,
        size: tuple[int, int],
        look: np.ndarray,
        sides: tuple[str, ...],
    ) -> None:
        options = ort.SessionOptions()
        options.log_severity_level = _ONLY_ERRORS
        for side, long in zip(sides, (1, *size), strict=True):
            options.add_free_dimension_override_by_name(side, long)
        cards = [_CARD, "CPUExecutionProvider"]
        self._runs = ort.InferenceSession(str(path), options, providers=cards)
        self._name = self._runs.get_inputs()[0].name
        self._size = size
        self._mean, self._spread = look

    def see(self, picture: Image.Image) -> np.ndarray:
        """What it says first of the whole picture."""
        small = picture.resize(self._size, Image.Resampling.BILINEAR)
        dots = (np.asarray(small, np.float32) / _WHITE - self._mean) / self._spread
        return self._runs.run(None, {self._name: dots.transpose(2, 0, 1)[None]})[0]


def opened(
    name: str,
    size: tuple[int, int],
    mean: tuple[float, ...] = (0.0,) * 3,
    spread: tuple[float, ...] = (1.0,) * 3,
    sides: tuple[str, ...] = ("batch", "width", "height"),
) -> Model | None:
    """``size``: width and height it sees a picture in; ``mean`` and ``spread``: of the
    colours it has been taught with; ``sides``: what it calls how many, how wide and how
    high. None where it is not installed."""
    path = MODELS / f"{name}.onnx"
    if ort is None or not path.exists():
        logger.warning("she sees without the model %r", name)
        return None
    return Model(path, size, np.array((mean, spread), np.float32), sides)
