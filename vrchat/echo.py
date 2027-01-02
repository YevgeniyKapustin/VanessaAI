"""Her own voice, known by its sound when it comes back to her ears.

Whoever listens to her without headphones sends it back through their microphone. The
brain keeps a copy of what it has the mouth say and holds it against what the ears bring.
Without it her own voice would cut her short.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from itertools import pairwise

import numpy as np

# Frames a second, as the ears count them, and how many of them are held against hers.
RATE, WINDOW = 50, 32
# What a microphone and the line of the game leave of a voice, in hertz.
_LOWEST, _HIGHEST, _BANDS = 200.0, 4000.0, 10
# On the way to the other and back it is so long, in frames.
_SOONEST, _LATEST = 3, 110
# So alike, from -1 to 1, are only a voice and its echo; till she knows how long hers is on
# the way, and once she knows it: an echo is always as late as it was. And what is so much
# alike is surely the echo alone.
_ALIKE, _AS_LATE, _ALONE = 0.55, 0.38, 0.66
# She learns it so fast, and believes it from here on. It may be so many frames off.
_LEARNS, _KNOWS, _OFF = 0.12, 0.3, 2
# Of the last so many frames: louder than her echo would be now, in natural logarithms of
# power, and somebody speaks over it: bad speakers and a microphone that evens a voice out
# change that much by themselves. In a room a sound dies away by so much a frame.
_LATELY, _OVER, _DIES, _HOLDS = 8, 1.6, 0.3, 12
# She has spoken for so many frames and nothing has come back: they wear headphones.
_NOTHING = 100
# What is so much quieter than the loudest, in natural logarithms, is no voice.
_DEEP, _LOUD = 7.0, 4.0
_QUIETEST = 1e-9


class Echo:
    def __init__(self) -> None:
        # When each frame of hers sounds, and what it is made of.
        self._own: deque[tuple[float, np.ndarray]] = deque(maxlen=4 * _LATEST)
        self._ends = 0.0
        self._rest = np.zeros(0, np.float32)
        self._lock = threading.Lock()
        # How alike the two have been lately, for each time on the way.
        self._trace = np.zeros(_LATEST - _SOONEST + 1, np.float32)
        # What is left of its loudness on the way; None: not known yet. And for how many
        # frames of hers nothing has come back.
        self._left: float | None = None
        self._unheard = 0

    def says(self, rate: int, sound: bytes) -> None:
        """A piece goes to her mouth, behind those before it."""
        now = time.monotonic()
        with self._lock:
            if now > self._ends:
                self._ends, self._rest = now, self._rest[:0]
            samples = np.frombuffer(sound, "<i2").astype(np.float32) / 32768
            samples = np.concatenate([self._rest, samples])
            size = rate // RATE
            whole = len(samples) // size
            self._rest = samples[whole * size :]
            for made in _made_of(samples[: whole * size].reshape(-1, size), rate):
                self._own.append((self._ends, made))
                self._ends += 1 / RATE

    def hushed(self) -> None:
        """What was to sound later never will."""
        now = time.monotonic()
        with self._lock:
            while self._own and self._own[-1][0] > now:
                self._own.pop()
            self._ends = min(self._ends, now)

    def silence(self) -> None:
        """A frame in which her ears hear nothing."""
        self._unheard += time.monotonic() < self._ends

    def is_hers(self, sound: np.ndarray, rate: int) -> bool:
        """``sound``: the last ``WINDOW`` frames she has heard."""
        own = self._lately()
        if own is None:
            return False
        # Whatever the volume of her client is.
        peak = max(float(np.abs(sound).max()), _QUIETEST)
        heard = _made_of((sound / peak).reshape(WINDOW, -1), rate)
        windows = np.lib.stride_tricks.sliding_window_view(own, WINDOW, axis=0)
        alike = _likeness(heard, windows.transpose(0, 2, 1))
        self._trace += _LEARNS * (alike - self._trace)
        late = int(self._trace.argmax())
        if self._trace[late] < _KNOWS:
            return self._unheard < _NOTHING and bool(alike.max() >= _ALIKE)
        self._unheard = 0
        there = float(alike[max(0, late - _OFF) : late + _OFF + 1].max())
        loud = heard.max(axis=1) + 2 * np.log(peak)
        over = loud - _dying(own.max(axis=1))[late : late + WINDOW]
        return there >= _AS_LATE and not self._is_over(over, loud, there)

    def _is_over(self, over: np.ndarray, loud: np.ndarray, alike: float) -> bool:
        """Too loud to be the echo alone."""
        voiced = loud > loud.max() - _LOUD
        if self._left is None or alike >= _ALONE:
            left = float(np.median(over[voiced]))
            known = left if self._left is None else self._left
            self._left = known + _LEARNS * (left - known)
        now = over[-_LATELY:][voiced[-_LATELY:]]
        return bool(len(now)) and float(now.mean()) - self._left > _OVER

    def _lately(self) -> np.ndarray | None:
        """All of hers that may be coming back now; None: she has been silent."""
        now = time.monotonic()
        first = now - (_LATEST + WINDOW) / RATE
        with self._lock:
            sounded = [(at, made) for at, made in self._own if first < at <= now]
        if not sounded:
            return None
        own = np.full((_LATEST + WINDOW, _BANDS), np.log(_QUIETEST), np.float32)
        for at, made in sounded:
            own[min(len(own) - 1, int((at - first) * RATE))] = made
        return own[:-_SOONEST]


def _made_of(frames: np.ndarray, rate: int) -> np.ndarray:
    """How loud each band is in each frame."""
    size = frames.shape[1]
    power = np.abs(np.fft.rfft(frames * np.hanning(size), axis=1)) ** 2 / size**2
    hertz = np.fft.rfftfreq(size, 1 / rate)
    edges = np.geomspace(_LOWEST, _HIGHEST, _BANDS + 1)
    bands = [
        power[:, (hertz >= low) & (hertz < high)].sum(axis=1)
        for low, high in pairwise(edges)
    ]
    return np.log(np.stack(bands, axis=1) + _QUIETEST).astype(np.float32)


def _likeness(heard: np.ndarray, windows: np.ndarray) -> np.ndarray:
    """Of each moment: how the bands go up and down together where a voice is heard."""
    loudest = heard.max(axis=1)
    voiced = loudest > loudest.max() - _LOUD
    heard = np.maximum(heard, heard.max() - _DEEP)[voiced]
    deepest = windows.max(axis=(1, 2), keepdims=True) - _DEEP
    windows = np.maximum(windows, deepest)[:, voiced]
    heard = heard - heard.mean(axis=0)
    windows = windows - windows.mean(axis=1, keepdims=True)
    together = (windows * heard).sum(axis=(1, 2))
    each = np.sqrt((windows**2).sum(axis=(1, 2)) * (heard**2).sum())
    return together / np.maximum(each, _QUIETEST)


def _dying(loud: np.ndarray) -> np.ndarray:
    """How loud her voice still is in a room, frame by frame."""
    held = loud.copy()
    for since in range(1, _HOLDS):
        held[since:] = np.maximum(held[since:], loud[:-since] - _DIES * since)
    return held
