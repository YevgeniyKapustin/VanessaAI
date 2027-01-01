"""OSC, the way VRChat lets a program move a body: one address and its values a packet."""

from __future__ import annotations

import socket
import struct

# Her client listens there: the user's own one keeps 9000, see start-vrchat.cmd.
PORT = 9100


class Osc:
    def __init__(self, port: int = PORT) -> None:
        self._to = ("127.0.0.1", port)
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, address: str, *values: bool | float | str) -> None:
        self._socket.sendto(packet(address, *values), self._to)


def packet(address: str, *values: bool | float | str) -> bytes:
    told = [_told(value) for value in values]
    tags = "," + "".join(tag for tag, _ in told)
    return _text(address) + _text(tags) + b"".join(data for _, data in told)


def _told(value: bool | float | str) -> tuple[str, bytes]:
    if isinstance(value, bool):
        return ("T" if value else "F"), b""
    if isinstance(value, int):
        return "i", struct.pack(">i", value)
    if isinstance(value, float):
        return "f", struct.pack(">f", value)
    return "s", _text(value)


def _text(text: str) -> bytes:
    """Ends with a zero and is filled up to four bytes."""
    data = text.encode() + b"\0"
    return data + b"\0" * (-len(data) % 4)
