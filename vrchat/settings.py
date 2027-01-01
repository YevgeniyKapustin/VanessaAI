"""The settings of VRChat, where the game keeps them: in the registry, in Unity's way.

Unity adds a hash to every name and writes a fraction as eight bytes under the type of a
four byte number, so the usual functions cannot read or write it.
"""

from __future__ import annotations

import ctypes
import struct
import winreg
from ctypes import wintypes as w

_PATH = r"Software\VRChat\VRChat"
_MISSING = 2
_LONGEST = 4096

# The type in the registry and the bytes as they lie there.
type Value = tuple[int, bytes]


def whole(value: int) -> Value:
    return winreg.REG_DWORD, struct.pack("<I", value)


def number(value: float) -> Value:
    return winreg.REG_DWORD, struct.pack("<d", value)


def text(value: str) -> Value:
    return winreg.REG_BINARY, value.encode() + b"\0"


class Settings:
    def __init__(self, path: str = _PATH) -> None:
        access = winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE
        self._key = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, access)
        self._windows = ctypes.windll.advapi32

    def get(self, name: str) -> Value | None:
        kind, size = w.DWORD(), w.DWORD(_LONGEST)
        data = ctypes.create_string_buffer(_LONGEST)
        failed = self._windows.RegQueryValueExW(
            w.HKEY(self._key.handle),
            _full(name),
            None,
            ctypes.byref(kind),
            data,
            ctypes.byref(size),
        )
        _check(failed, name)
        return None if failed else (kind.value, data.raw[: size.value])

    def put(self, name: str, value: Value | None) -> None:
        """None: there is no such setting."""
        key = w.HKEY(self._key.handle)
        if value is None:
            _check(self._windows.RegDeleteValueW(key, _full(name)), name)
            return
        kind, data = value
        failed = self._windows.RegSetValueExW(
            key, _full(name), 0, kind, data, len(data)
        )
        _check(failed, name)


def _full(name: str) -> str:
    """With the hash Unity adds to it."""
    found = 5381
    for byte in name.encode():
        found = (found * 33 ^ byte) & 0xFFFFFFFF
    return f"{name}_h{found}"


def _check(failed: int, name: str) -> None:
    if failed not in (0, _MISSING):
        raise OSError(failed, f"the registry refused {name!r}")
