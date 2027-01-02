"""A voice made four times smaller for the way: a thin line must not hold a talk up.

It is ADPCM: of each sample goes only how far it is from the one before, in four bits. Her
body packs what she hears and unpacks what she says by this same file, so nothing here may
need Hermes.
"""

from __future__ import annotations

import base64
from array import array
from itertools import accumulate
from typing import Any

_LOUDEST, _QUIETEST = 32767, -32768
# How large one step may be; a loud place takes larger ones, a quiet one smaller.
_STEPS = tuple(
    accumulate(
        range(88), lambda step, _: min(_LOUDEST, step + step // 10 + 1), initial=7
    )
)
_MOST = 7
_NEXT = (-1, -1, -1, -1, 2, 4, 6, 8)


class Packing:
    """Of one phrase: each piece goes on from where the last one ended."""

    def __init__(self) -> None:
        self._last = self._size = 0

    def pack(self, sound: bytes) -> dict[str, Any]:
        """``sound``: an even number of samples, 16 bits each."""
        begins = {"last": self._last, "size": self._size}
        codes = [self._code(sample) for sample in array("h", sound)]
        pairs = zip(codes[::2], codes[1::2], strict=True)
        packed = bytes(low | high << 4 for low, high in pairs)
        return {**begins, "packed": base64.b64encode(packed).decode("ascii")}

    def _code(self, sample: int) -> int:
        step, off = _STEPS[self._size], sample - self._last
        code = min(_MOST, (abs(off) << 2) // step)
        gone = (step >> 3) + (step * code >> 2)
        last = self._last + (gone if off >= 0 else -gone)
        self._last = max(_QUIETEST, min(_LOUDEST, last))
        self._size = max(0, min(len(_STEPS) - 1, self._size + _NEXT[code]))
        return code if off >= 0 else code | 8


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
