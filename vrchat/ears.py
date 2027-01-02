"""What she hears, cut into phrases: where a voice begins, where it ends, from which side.

Only loudness is looked at, against what is usual here, so the volume of her client may
be as low as one likes. What is no speech the recognition on the host throws away. It
gets a phrase while it is still spoken.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Protocol

import numpy as np

from vrchat.echo import WINDOW, Echo
from vrchat.loopback import CHANNELS, RATE, sound_of

_FRAME = RATE // 50  # 20 ms
# So many of the last frames are loud: somebody speaks.
_WINDOW, _LOUD = 6, 4
# What was before that belongs to the phrase too.
_BEFORE = 20
# So many quiet frames end it, and no phrase is longer. She begins to think then, and if
# they go on after all, she lets them.
_PAUSE, _LONGEST = 16, 1250
# By so many frames she asks herself whose voice it is, and a phrase goes on its way.
_STEP = 4
# Loud frames after which it is surely somebody's voice and no knock, and after which
# they do not only murmur along but want the word, also with a breath between two words.
_SURE, _INSISTS = 12, 24
_BREATH = 40
# Louder than the background so many times, and not a whisper of the usual voice.
_ABOVE, _OF_USUAL, _LEAST = 4.0, 0.05, 3e-5
_FLOOR_RISES = 1.005
# Full silence comes as nothing at all: from so long a gap it is filled in.
_GAP = 0.1
_PEAK = 0.7 * 32767


class Heard(Protocol):
    """Called on the ears' own thread."""

    def voice(self, side: float) -> None:
        """Somebody speaks, and how far to the right, from -1 to 1."""

    def sound(self, samples: bytes) -> None:
        """What they have said since."""

    def insists(self) -> None:
        """They go on speaking."""

    def ended(self, seconds: float) -> None:
        """The phrase is over, and how long it was."""


class Ears:
    def __init__(self, heard: Heard, echo: Echo) -> None:
        self._heard = heard
        self._echo = echo
        self._rest = np.zeros((0, CHANNELS), np.float32)
        self._last: deque[np.ndarray] = deque(maxlen=WINDOW)
        self._loud: deque[bool] = deque(maxlen=_WINDOW)
        # Of this phrase, what has not gone on its way yet.
        self._phrase: list[np.ndarray] = []
        self._speaks = False
        # Loud frames of somebody else's, those of them not looked at yet, the quiet ones
        # since, and all the frames of the phrase.
        self._voiced = self._new = self._quiet = self._long = 0
        self._floor = self._usual = self._peak = 0.0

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
        level = float(np.sqrt((frame**2).mean()))
        loud = self._is_loud(level)
        self._last.append(frame)
        if self._phrase or self._speaks:
            self._go_on(frame, level, loud=loud)
            return
        self._loud.append(loud)
        self._quiet += 1
        self._echo.silence()
        if sum(self._loud) >= _LOUD:
            if self._quiet > _BREATH:
                self._voiced = 0
            self._phrase = list(self._last)[-_BEFORE:]
            self._new, self._quiet, self._long = sum(self._loud), 0, 0

    def _is_loud(self, level: float) -> bool:
        above = max(self._floor * _ABOVE, self._usual * _OF_USUAL, _LEAST)
        rising = max(self._floor, _LEAST / _ABOVE) * _FLOOR_RISES
        self._floor = min(level, rising)
        return level > above

    def _go_on(self, frame: np.ndarray, level: float, *, loud: bool) -> None:
        self._phrase.append(frame)
        self._long += 1
        self._quiet = 0 if loud else self._quiet + 1
        self._new += loud
        if loud and self._speaks:
            self._usual += (level - self._usual) / _PAUSE
        if self._long % _STEP == 0:
            self._step()
        if self._quiet >= _PAUSE or self._long >= _LONGEST:
            self._end()

    def _step(self) -> None:
        before = self._voiced
        self._count()
        if not self._speaks and self._voiced >= _SURE:
            self._begin()
        if self._speaks:
            self._pass_on()
        if before < _INSISTS <= self._voiced:
            self._heard.insists()

    def _count(self) -> None:
        """The loud frames that are somebody else's."""
        if self._new and self._is_hers():
            # It is not forgotten at once: between two words of theirs she hears hers.
            self._voiced = max(0, self._voiced - 1)
        else:
            self._voiced += self._new
        self._new = 0
        if not self._voiced and not self._speaks:
            # The phrase of the other has not begun yet.
            self._phrase = self._phrase[-_BEFORE:]

    def _begin(self) -> None:
        said = np.concatenate(self._phrase)
        self._speaks, self._peak = True, 0.0
        if not self._usual:
            self._usual = float(np.sqrt((said**2).mean()))
        self._heard.voice(_side(said))

    def _pass_on(self) -> None:
        """Made as loud as a voice should be, whatever the volume was."""
        sound = np.concatenate(self._phrase).mean(axis=1)
        self._phrase = []
        self._peak = max(self._peak, float(np.abs(sound).max()), _LEAST)
        self._heard.sound((sound * (_PEAK / self._peak)).astype("<i2").tobytes())

    def _end(self) -> None:
        if self._speaks:
            if self._phrase:
                self._pass_on()
            self._heard.ended(self._long * _FRAME / RATE)
        self._speaks, self._phrase = False, []
        self._loud.clear()

    def _is_hers(self) -> bool:
        if len(self._last) < WINDOW:
            return False
        lately = np.concatenate(self._last).mean(axis=1)
        return self._echo.is_hers(lately, RATE)


def _side(sound: np.ndarray) -> float:
    left, right = np.sqrt((sound**2).mean(axis=0))
    return float((right - left) / (right + left))
