"""What she hears, cut into phrases: where a voice begins, where it ends, from which side.

Only loudness is looked at, against what is usual here, so the volume of her client may
be as low as one likes. What is no speech the recognition on the host throws away.
"""

from __future__ import annotations

import io
import threading
import time
import wave
from collections import deque
from collections.abc import Callable

import numpy as np

from vrchat.loopback import CHANNELS, RATE, sound_of

_FRAME = RATE // 50  # 20 ms
# So many of the last frames are loud: somebody speaks.
_WINDOW, _LOUD = 6, 4
# What was before that belongs to the phrase too.
_BEFORE = 20
# So many quiet frames end it, and no phrase is longer.
_PAUSE, _LONGEST = 24, 1250
# Loud frames after which it is surely a voice and no knock.
_SURE = 12
# Louder than the background so many times, and not a whisper of the usual voice.
_ABOVE, _OF_USUAL, _LEAST = 4.0, 0.05, 3e-5
_FLOOR_RISES = 1.005
# Full silence comes as nothing at all: from so long a gap it is filled in.
_GAP = 0.1
_PEAK = 0.7 * 32767


class Ears:
    """``on_voice``: somebody speaks, and how far to the right, from -1 to 1.
    ``on_phrase``: the whole phrase, a WAV. Both are called on the ears' own thread."""

    def __init__(
        self, on_voice: Callable[[float], None], on_phrase: Callable[[bytes], None]
    ) -> None:
        self._on_voice = on_voice
        self._on_phrase = on_phrase
        self._rest = np.zeros((0, CHANNELS), np.float32)
        self._recent: deque[np.ndarray] = deque(maxlen=_BEFORE)
        self._loud: deque[bool] = deque(maxlen=_WINDOW)
        self._phrase: list[np.ndarray] = []
        self._voiced = self._quiet = 0
        self._floor = self._usual = 0.0

    def listen(self, pid: int, stop: threading.Event) -> None:
        """To one program, until told to stop."""
        begun, heard = time.monotonic(), 0
        for piece in sound_of(pid, stop):
            self.take(piece)
            heard += len(piece)
            missing = int((time.monotonic() - begun) * RATE) - heard
            if missing > _GAP * RATE:
                self.take(np.zeros((missing, CHANNELS), np.float32))
                heard += missing

    def take(self, sound: np.ndarray) -> None:
        sound = np.concatenate([self._rest, sound])
        whole = len(sound) // _FRAME * _FRAME
        self._rest = sound[whole:]
        for start in range(0, whole, _FRAME):
            self._frame(sound[start : start + _FRAME])

    def _frame(self, frame: np.ndarray) -> None:
        loud = self._is_loud(float(np.sqrt((frame**2).mean())))
        if self._phrase:
            self._go_on(frame, loud=loud)
            return
        self._recent.append(frame)
        self._loud.append(loud)
        if sum(self._loud) >= _LOUD:
            self._phrase = list(self._recent)
            self._voiced, self._quiet = sum(self._loud), 0

    def _is_loud(self, level: float) -> bool:
        above = max(self._floor * _ABOVE, self._usual * _OF_USUAL, _LEAST)
        rising = max(self._floor, _LEAST / _ABOVE) * _FLOOR_RISES
        self._floor = min(level, rising)
        return level > above

    def _go_on(self, frame: np.ndarray, *, loud: bool) -> None:
        self._phrase.append(frame)
        self._quiet = 0 if loud else self._quiet + 1
        self._voiced += loud
        if loud and self._voiced == _SURE:
            self._on_voice(_side(np.concatenate(self._phrase)))
        if self._quiet >= _PAUSE or len(self._phrase) >= _LONGEST:
            self._end()

    def _end(self) -> None:
        phrase, self._phrase = np.concatenate(self._phrase), []
        self._recent.clear()
        self._loud.clear()
        if self._voiced < _SURE:
            return
        level = float(np.sqrt((phrase**2).mean()))
        self._usual = (self._usual + level) / 2 if self._usual else level
        self._on_phrase(_wav(phrase.mean(axis=1)))


def _side(sound: np.ndarray) -> float:
    left, right = np.sqrt((sound**2).mean(axis=0))
    return float((right - left) / (right + left))


def _wav(sound: np.ndarray) -> bytes:
    """Made as loud as a voice should be, whatever the volume was."""
    even = (sound * (_PEAK / np.abs(sound).max())).astype("<i2")
    file = io.BytesIO()
    with wave.open(file, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(even.tobytes())
    return file.getvalue()
