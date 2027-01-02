"""Her voice as it comes, packed on the host (``spinal_cord/vrchat/packing.py``)."""

from __future__ import annotations

import base64
from array import array
from itertools import accumulate

_LOUDEST, _QUIETEST = 32767, -32768
# The same steps as there.
_STEPS = tuple(
    accumulate(
        range(88), lambda step, _: min(_LOUDEST, step + step // 10 + 1), initial=7
    )
)
_NEXT = (-1, -1, -1, -1, 2, 4, 6, 8)


def unpacked(packed: str, last: int, size: int) -> bytes:
    """Samples of 16 bits; ``last`` and ``size``: where the piece before has ended."""
    sound = array("h")
    for pair in base64.b64decode(packed):
        for code in (pair & 15, pair >> 4):
            step, far = _STEPS[size], code & 7
            gone = (step >> 3) + (step * far >> 2)
            last = max(
                _QUIETEST, min(_LOUDEST, last - gone if code & 8 else last + gone)
            )
            size = max(0, min(len(_STEPS) - 1, size + _NEXT[far]))
            sound.append(last)
    return sound.tobytes()
