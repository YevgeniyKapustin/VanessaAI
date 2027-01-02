"""Brings the two models of her sight, once: ``python -m vrchat.fetch``, about 95 MB.

Who is a person: anime_person_detection of deepghs (MIT). How far all is: Depth Anything V2,
small, taught with the metres of rooms (Apache 2.0). Both come from Hugging Face, each of
one certain version, and a file that is not the one that is meant is not kept.
"""

from __future__ import annotations

import hashlib
import logging
import tempfile
import urllib.request
from pathlib import Path

import numpy as np

from vrchat.depth import SIZE
from vrchat.model import MODELS
from vrchat.settled import settle

logger = logging.getLogger(__name__)

_FROM, _LONGEST = "https://huggingface.co/", 120.0
_PEOPLE = (
    (
        "deepghs/anime_person_detection/resolve/"
        "e39c744c22432ad01f91dd254fe2b02c8d878b8c/person_detect_v1.3_s/model.onnx"
    ),
    "6da88929438cd442e31e45ff4f934dd2d7eb9cf7a423c22885d650ee52550f90",
)
_FAR = (
    (
        "Rishabh12j/depth-anything-v2-metric-indoor-small-ONNX/resolve/"
        "9997d351b740748a0e9d6fa9ccd307a2d7553732/onnx/model_fp16.onnx"
    ),
    "1751b81d9546df5601ff3c78e3de99eaf143004d11c505b1b31f0db3d43c0ba7",
)


def fetch() -> None:
    MODELS.mkdir(exist_ok=True)
    (MODELS / "people.onnx").write_bytes(_brought(*_PEOPLE))
    wide, high = SIZE
    nothing = np.zeros((1, 3, high, wide), np.float32)
    with tempfile.TemporaryDirectory() as folder:
        whole = Path(folder, "whole.onnx")
        whole.write_bytes(_brought(*_FAR))
        settle(whole, MODELS / "far.onnx", {"height": high, "width": wide}, nothing)
    logger.info("she has both")


def _brought(name: str, promised: str) -> bytes:
    logger.info("brings %s", name)
    with urllib.request.urlopen(_FROM + name, timeout=_LONGEST) as answer:  # noqa: S310
        body = answer.read()
    if hashlib.sha256(body).hexdigest() != promised:
        raise ValueError(f"{name} is another file than it was")
    return body


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    fetch()
