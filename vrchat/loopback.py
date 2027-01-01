"""The sound of one program and nothing else, through WASAPI process loopback.

Windows gives it for any program from version 2004 on. So her body hears the room and
never her own voice, and what else the computer plays does not reach her.
"""

from __future__ import annotations

import ctypes
import threading
from collections.abc import Iterator
from ctypes import wintypes as w

import numpy as np

from vrchat.com import Blob, Guid, Handler, Interface

RATE = 16000
CHANNELS = 2

_DEVICE = "VAD\\Process_Loopback"
_PROCESS_LOOPBACK, _WITH_CHILDREN = 1, 0
_FLOAT, _SAMPLE = 3, 4
_LOOPBACK, _EVENTS, _CONVERT = 0x00020000, 0x00040000, 0x80000000
_BUFFER = 200_000  # 20 ms, in units of 100 ns
_SILENT = 2
_WAIT_MS = 200
_ACTIVATION_S = 5.0
_MULTITHREADED = 0

# Places of the methods in their tables.
_INITIALIZE, _START, _STOP, _SET_EVENT, _SERVICE = 3, 10, 11, 13, 14
_GET_BUFFER, _RELEASE_BUFFER, _NEXT_PACKET = 3, 4, 5
_ACTIVATE_RESULT = 3
_CLIENT = "1cb9ad4c-dbfa-4c32-b178-c2f568a703b2"
_CAPTURE = "c8adbd64-e71e-48a0-a4de-185c395cd317"


class _Asked(ctypes.Structure):
    """AUDIOCLIENT_ACTIVATION_PARAMS."""

    _fields_ = (("kind", w.DWORD), ("pid", w.DWORD), ("mode", w.DWORD))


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


def sound_of(pid: int, stop: threading.Event) -> Iterator[np.ndarray]:
    """Frames of (left, right) as they come. Nothing at all comes in full silence,
    so an empty piece is given then."""
    ctypes.OleDLL("ole32").CoInitializeEx(None, _MULTITHREADED)
    event = ctypes.windll.kernel32.CreateEventW(None, False, False, None)
    client = _activated(pid)
    try:
        capture = _started(client, event)
        while not stop.is_set():
            ctypes.windll.kernel32.WaitForSingleObject(event, _WAIT_MS)
            yield _taken(capture)
        client.call(_STOP)
        capture.release()
    finally:
        client.release()
        ctypes.windll.kernel32.CloseHandle(event)


def _activated(pid: int) -> Interface:
    asked = _Asked(_PROCESS_LOOPBACK, pid, _WITH_CHILDREN)
    variant = Blob.of(asked)
    handler, operation = Handler(), ctypes.c_void_p()
    ctypes.OleDLL("mmdevapi").ActivateAudioInterfaceAsync(
        ctypes.c_wchar_p(_DEVICE),
        ctypes.byref(Guid.of(_CLIENT)),
        ctypes.byref(variant),
        handler.pointer,
        ctypes.byref(operation),
    )
    if not handler.ready.wait(_ACTIVATION_S):
        raise TimeoutError("Windows gives no sound of this program")
    result, client = ctypes.c_long(), ctypes.c_void_p()
    Interface(operation).call(
        _ACTIVATE_RESULT, ctypes.byref(result), ctypes.byref(client)
    )
    if result.value:
        raise ctypes.WinError(result.value)
    return Interface(client)


def _started(client: Interface, event: int) -> Interface:
    frame = CHANNELS * _SAMPLE
    sound = _Format(_FLOAT, CHANNELS, RATE, RATE * frame, frame, _SAMPLE * 8, 0)
    client.call(
        _INITIALIZE,
        ctypes.c_int(0),
        w.DWORD(_LOOPBACK | _EVENTS | _CONVERT),
        ctypes.c_longlong(_BUFFER),
        ctypes.c_longlong(0),
        ctypes.byref(sound),
        None,
    )
    client.call(_SET_EVENT, w.HANDLE(event))
    capture = ctypes.c_void_p()
    client.call(_SERVICE, ctypes.byref(Guid.of(_CAPTURE)), ctypes.byref(capture))
    client.call(_START)
    return Interface(capture)


def _taken(capture: Interface) -> np.ndarray:
    pieces = []
    while frames := _next(capture):
        data, flags = ctypes.c_void_p(), w.DWORD()
        count = w.UINT(frames)
        capture.call(
            _GET_BUFFER,
            ctypes.byref(data),
            ctypes.byref(count),
            ctypes.byref(flags),
            None,
            None,
        )
        size = count.value * CHANNELS * _SAMPLE
        piece = np.frombuffer(ctypes.string_at(data, size), np.float32)
        pieces.append(piece * 0 if flags.value & _SILENT else piece)
        capture.call(_RELEASE_BUFFER, count)
    joined = np.concatenate(pieces) if pieces else np.zeros(0, np.float32)
    return joined.reshape(-1, CHANNELS)


def _next(capture: Interface) -> int:
    frames = w.UINT()
    capture.call(_NEXT_PACKET, ctypes.byref(frames))
    return frames.value
