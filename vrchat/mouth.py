"""Her voice: it goes into a virtual cable, and VRChat takes the other end as a microphone."""

from __future__ import annotations

import ctypes
import logging
import queue
import threading
from contextlib import suppress
from ctypes import wintypes as w

logger = logging.getLogger(__name__)

# Windows cuts the names of devices to 31 letters.
CABLE = "CABLE Input"
_DONE, _BITS = 1, 16


class _Format(ctypes.Structure):
    """WAVEFORMATEX."""

    _pack_ = 1
    _layout_ = "ms"
    _fields_ = (
        ("tag", w.WORD),
        ("channels", w.WORD),
        ("rate", w.DWORD),
        ("bytes_per_second", w.DWORD),
        ("frame", w.WORD),
        ("bits", w.WORD),
        ("extra", w.WORD),
    )


class _Header(ctypes.Structure):
    """WAVEHDR."""

    _fields_ = (
        ("data", ctypes.c_char_p),
        ("size", w.DWORD),
        ("recorded", w.DWORD),
        ("user", ctypes.c_void_p),
        ("flags", w.DWORD),
        ("loops", w.DWORD),
        ("next", ctypes.c_void_p),
        ("reserved", ctypes.c_void_p),
    )


class _Caps(ctypes.Structure):
    """WAVEOUTCAPSW."""

    _fields_ = (
        ("maker", w.WORD),
        ("product", w.WORD),
        ("version", w.UINT),
        ("name", w.WCHAR * 32),
        ("formats", w.DWORD),
        ("channels", w.WORD),
        ("reserved", w.WORD),
        ("support", w.DWORD),
    )


class Mouth:
    """Pieces of sound one after another, on a thread of its own."""

    def __init__(self, name: str = CABLE) -> None:
        self._name = name
        self._cable: w.HANDLE | None = None
        self._rate = 0
        self._missed = False
        # None: not a sound more of what there is.
        self._pieces: queue.Queue[tuple[int, bytes] | None] = queue.Queue()
        threading.Thread(target=self._run, daemon=True).start()

    def say(self, rate: int, sound: bytes) -> None:
        self._pieces.put((rate, sound))

    def hush(self) -> None:
        """At once, in the middle of a word too."""
        with suppress(queue.Empty):
            while True:
                self._pieces.get_nowait()
        self._pieces.put(None)

    def _run(self) -> None:
        playing: list[_Header] = []
        while True:
            piece = self._pieces.get()
            if piece is None:
                self._reset()
            elif cable := self._for(piece[0]):
                playing = [header for header in playing if not _gone(cable, header)]
                playing.append(_play(cable, piece[1]))

    def _reset(self) -> None:
        """Windows lets go of all it has not played."""
        if self._cable is not None:
            ctypes.windll.winmm.waveOutReset(self._cable)

    def _for(self, rate: int) -> w.HANDLE | None:
        """The cable open for this kind of sound; None while there is none."""
        if self._cable is None or rate != self._rate:
            self._cable, self._rate = _opened(self._name, rate), rate
        if self._cable is None and not self._missed:
            logger.warning("no %r: only the words above her", self._name)
        self._missed = self._cable is None
        return self._cable


def device(name: str) -> int | None:
    """Its number in Windows."""
    winmm, caps = ctypes.windll.winmm, _Caps()
    for number in range(winmm.waveOutGetNumDevs()):
        winmm.waveOutGetDevCapsW(number, ctypes.byref(caps), ctypes.sizeof(caps))
        if caps.name.startswith(name):
            return number
    return None


def _opened(name: str, rate: int) -> w.HANDLE | None:
    number = device(name)
    if number is None:
        return None
    handle, sound = w.HANDLE(), _Format(1, 1, rate, rate * 2, 2, _BITS, 0)
    failed = ctypes.windll.winmm.waveOutOpen(
        ctypes.byref(handle), number, ctypes.byref(sound), None, None, 0
    )
    if failed:
        logger.warning("%r did not open: %s", name, failed)
        return None
    return handle


def _play(device: w.HANDLE, sound: bytes) -> _Header:
    header = _Header(data=sound, size=len(sound))
    size = ctypes.sizeof(header)
    ctypes.windll.winmm.waveOutPrepareHeader(device, ctypes.byref(header), size)
    ctypes.windll.winmm.waveOutWrite(device, ctypes.byref(header), size)
    return header


def _gone(device: w.HANDLE, header: _Header) -> bool:
    """Windows is done with this piece, its memory may go."""
    if not header.flags & _DONE:
        return False
    ctypes.windll.winmm.waveOutUnprepareHeader(
        device, ctypes.byref(header), ctypes.sizeof(header)
    )
    return True
