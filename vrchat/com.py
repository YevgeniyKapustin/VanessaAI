"""As much of Windows' COM as her ears need, with nothing but ctypes."""

from __future__ import annotations

import ctypes
import threading
import uuid
from ctypes import wintypes as w

_UNKNOWN = "00000000-0000-0000-c000-000000000046"
_HANDLER = "41d949ab-9862-444a-80f6-c261334da5eb"
# Without it Windows refuses a handler that it may call from any thread.
_AGILE = "94ea2b94-e9cc-49e0-c0ff-ee64ca8f5b90"
_OK, _NO_INTERFACE = 0, -2147467262
_RELEASE = 2
_BLOB = 65


class Guid(ctypes.Structure):
    _fields_ = (("raw", ctypes.c_ubyte * 16),)

    @classmethod
    def of(cls, text: str) -> Guid:
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)


class Blob(ctypes.Structure):
    """PROPVARIANT with a structure in it."""

    _fields_ = (
        ("kind", w.WORD),
        ("reserved", w.WORD * 3),
        ("size", w.ULONG),
        ("data", ctypes.c_void_p),
    )

    @classmethod
    def of(cls, what: ctypes.Structure) -> Blob:
        blob = cls(kind=_BLOB, size=ctypes.sizeof(what), data=ctypes.addressof(what))
        blob.kept = what
        return blob


_QUERY = ctypes.WINFUNCTYPE(
    ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
)
_COUNT = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)
_DONE = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)


class Handler:
    """A COM object made by hand: Windows tells it that the sound is ready."""

    def __init__(self) -> None:
        self.ready = threading.Event()
        ours = {uuid.UUID(name).bytes_le for name in (_UNKNOWN, _HANDLER, _AGILE)}

        def query(this: int, wanted: int, found: ctypes._Pointer) -> int:
            known = ctypes.string_at(wanted, 16) in ours
            found[0] = this if known else None
            return _OK if known else _NO_INTERFACE

        def done(_this: int, _operation: int) -> int:
            self.ready.set()
            return _OK

        # Python keeps the object, so it is never counted down to nothing.
        self._methods = (
            _QUERY(query),
            _COUNT(lambda _: 1),
            _COUNT(lambda _: 1),
            _DONE(done),
        )
        table = (ctypes.c_void_p * 4)(
            *(ctypes.cast(method, ctypes.c_void_p) for method in self._methods)
        )
        self._table = table
        self._object = ctypes.c_void_p(ctypes.addressof(table))
        self.pointer = ctypes.byref(self._object)


class Interface:
    """A pointer to a COM interface, its methods called by their place."""

    def __init__(self, pointer: ctypes.c_void_p) -> None:
        self._pointer = pointer
        table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))
        self._table = table.contents

    def call(self, place: int, *arguments: object) -> None:
        kinds = [
            type(item) if isinstance(item, ctypes._SimpleCData) else ctypes.c_void_p
            for item in arguments
        ]
        method = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *kinds)
        method(self._table[place])(self._pointer, *arguments)

    def release(self) -> None:
        _COUNT(self._table[_RELEASE])(self._pointer)
