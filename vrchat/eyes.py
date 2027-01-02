"""What her client shows: the picture of its window, also under other windows."""

from __future__ import annotations

import ctypes
import io
from ctypes import wintypes as w

import numpy as np
from PIL import Image

from vrchat import game

_WHOLE = 2  # PW_RENDERFULLCONTENT: what the video card draws too
# PER_MONITOR_AWARE_V2. Without it Windows tells the size of a window in its enlarged
# dots, the game still draws in real ones, and the right and lower edges are cut off.
_REAL_DOTS = ctypes.c_void_p(-4)
_ROWS_FROM_TOP = -1
_SIDE, _QUALITY, _FINE = 768, 70, 92
# A view is new from this mean difference of its small grey copies, of 255.
_NEW, _SMALL = 6.0, (32, 18)


class _Bitmap(ctypes.Structure):
    """BITMAPINFOHEADER."""

    _fields_ = (
        ("size", w.DWORD),
        ("width", w.LONG),
        ("height", w.LONG),
        ("planes", w.WORD),
        ("bits", w.WORD),
        ("compression", w.DWORD),
        ("image", w.DWORD),
        ("x", w.LONG),
        ("y", w.LONG),
        ("used", w.DWORD),
        ("important", w.DWORD),
    )


class Eyes:
    def __init__(self, pid: int) -> None:
        """``pid``: her client."""
        self._pid = pid
        self._last: np.ndarray | None = None
        # The picture is so many times wider than high.
        self.wide = 16 / 9

    def picture(self) -> Image.Image | None:
        """None when the window shows nothing."""
        window = game.window(self._pid)
        return taken(window) if window else None

    def photo(self) -> bytes | None:
        """A JPEG as large as she sees."""
        picture = self.picture()
        return _jpeg(picture, _FINE) if picture else None

    def look(self) -> bytes | None:
        """A JPEG, small."""
        picture = self.picture()
        if picture is None:
            return None
        self._last, self.wide = _small(picture), picture.width / picture.height
        picture.thumbnail((_SIDE, _SIDE))
        return _jpeg(picture, _QUALITY)

    def glance(self) -> bytes | None:
        """The same, but None also when it is the view she has just had."""
        last, picture = self._last, self.look()
        if picture is None or last is None or self._last is None:
            return picture
        return picture if np.abs(self._last - last).mean() > _NEW else None


def _jpeg(picture: Image.Image, quality: int) -> bytes:
    file = io.BytesIO()
    picture.save(file, "JPEG", quality=quality)
    return file.getvalue()


def _small(picture: Image.Image) -> np.ndarray:
    return np.asarray(picture.convert("L").resize(_SMALL), np.float32)


def taken(window: int) -> Image.Image | None:
    user, gdi, place = ctypes.windll.user32, ctypes.windll.gdi32, w.RECT()
    user.SetThreadDpiAwarenessContext(_REAL_DOTS)
    user.GetClientRect(w.HWND(window), ctypes.byref(place))
    width, height = place.right, place.bottom
    if not width or not height:
        return None
    user.GetDC.restype = gdi.CreateCompatibleDC.restype = w.HDC
    gdi.CreateDIBSection.restype = gdi.SelectObject.restype = w.HANDLE
    screen = w.HDC(user.GetDC(None))
    memory = w.HDC(gdi.CreateCompatibleDC(screen))
    head = _Bitmap(
        size=ctypes.sizeof(_Bitmap),
        width=width,
        height=height * _ROWS_FROM_TOP,
        planes=1,
        bits=32,
    )
    dots = ctypes.c_void_p()
    bitmap = w.HANDLE(
        gdi.CreateDIBSection(memory, ctypes.byref(head), 0, ctypes.byref(dots), None, 0)
    )
    before = w.HANDLE(gdi.SelectObject(memory, bitmap))
    drawn = user.PrintWindow(w.HWND(window), memory, _WHOLE | 1)
    raw = ctypes.string_at(dots, width * height * 4) if drawn else b""
    gdi.SelectObject(memory, before)
    gdi.DeleteObject(bitmap)
    gdi.DeleteDC(memory)
    user.ReleaseDC(None, screen)
    if not any(raw[:: max(1, len(raw) // 5000)]):
        return None
    return Image.frombuffer("RGB", (width, height), raw, "raw", "BGRX", 0, 1)
