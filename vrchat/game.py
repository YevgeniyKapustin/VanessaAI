"""Her client of VRChat among the programs of this computer.

Two clients run side by side, the owner's and hers, and only hers listens on her OSC
port. Its process knows its window.
"""

from __future__ import annotations

import ctypes
import socket
from ctypes import wintypes as w

from vrchat.osc import PORT

_OWNERS = 1
_TITLE = "VRChat"


class _Row(ctypes.Structure):
    """MIB_UDPROW_OWNER_PID."""

    _fields_ = (("address", w.DWORD), ("port", w.DWORD), ("pid", w.DWORD))


def process(port: int = PORT) -> int | None:
    """Who listens on her port; None while her client is off."""
    table = _udp_table()
    count = w.DWORD.from_buffer_copy(table).value if table else 0
    rows = (_Row * count).from_buffer_copy(table, ctypes.sizeof(w.DWORD))
    for row in rows:
        if socket.ntohs(row.port & 0xFFFF) == port:
            return row.pid
    return None


def window(pid: int) -> int | None:
    """The window of the game, not of its console or of its crash handler."""
    found: list[int] = []

    def look(handle: int, _: int) -> bool:
        owner, title = w.DWORD(), ctypes.create_unicode_buffer(64)
        ctypes.windll.user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
        ctypes.windll.user32.GetWindowTextW(handle, title, len(title))
        shown = ctypes.windll.user32.IsWindowVisible(handle)
        if owner.value == pid and shown and title.value.startswith(_TITLE):
            found.append(handle)
        return True

    each = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(look)
    ctypes.windll.user32.EnumWindows(each, 0)
    return found[0] if found else None


def _udp_table() -> bytes:
    size, ask = w.DWORD(), ctypes.windll.iphlpapi.GetExtendedUdpTable
    ask(None, ctypes.byref(size), False, socket.AF_INET, _OWNERS, 0)
    # It may grow between the two calls.
    size.value += 4096
    table = ctypes.create_string_buffer(size.value)
    failed = ask(table, ctypes.byref(size), False, socket.AF_INET, _OWNERS, 0)
    return b"" if failed else table.raw
