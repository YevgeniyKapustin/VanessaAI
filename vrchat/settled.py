"""The model of distance made for one size of picture.

It fits what it knows of places in a picture to the size of each one anew, on the
processor, and that takes ten times as long as all the rest. For one size it comes out the
same every time: it is worked out once and put into the file in place of that step. Only
the outermost fields of the file are touched (``onnx.proto``: the graph of a model, its
nodes, the numbers it knows, what it gives out).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import onnxruntime as ort

# Fields of a model, a graph, a node and a tensor.
_GRAPH = 7
_NODE, _KNOWN, _GIVES = 1, 5, 12
_OUTPUT, _KIND = 2, 4
_DIMS, _TYPE, _NAME, _RAW = 1, 2, 8, 9
_BYTES, _SLOW = 2, b"Resize"
# The bit of a byte that says that the number goes on.
_GOES_ON = 0x80
_TYPES = {np.dtype(np.float32): 1, np.dtype(np.float16): 10}

type Field = tuple[int, int, bytes]


def settle(
    source: Path, target: Path, size: dict[str, int], picture: np.ndarray
) -> None:
    """``size``: the names of its sides in the file, and how long they are to be."""
    model = list(_fields(source.read_bytes()))
    graph = list(_fields(next(body for field, _, body in model if field == _GRAPH)))
    slow = next(one for one in graph if _is_slow(one))
    name = _inside(slow[2], _OUTPUT)
    asked = [*graph, (_GIVES, _BYTES, _field(1, name))]
    value = _worked_out(_whole(model, asked), name.decode(), size, picture)
    done = [one for one in graph if one is not slow]
    done.append((_KNOWN, _BYTES, _tensor(name, value)))
    target.write_bytes(_whole(model, done))


def _worked_out(
    model: bytes, name: str, size: dict[str, int], picture: np.ndarray
) -> np.ndarray:
    options = ort.SessionOptions()
    # Put in order for speed, this step asks for what the processor cannot do.
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    for side, long in size.items():
        options.add_free_dimension_override_by_name(side, long)
    runs = ort.InferenceSession(model, options, providers=["CPUExecutionProvider"])
    return runs.run([name], {runs.get_inputs()[0].name: picture})[0]


def _is_slow(one: Field) -> bool:
    """The first of them fits the places, the others make the picture larger again."""
    return one[0] == _NODE and _inside(one[2], _KIND) == _SLOW


def _whole(model: list[Field], graph: list[Field]) -> bytes:
    inner = b"".join(_written(*one) for one in graph)
    return b"".join(
        _field(_GRAPH, inner) if one[0] == _GRAPH else _written(*one) for one in model
    )


def _tensor(name: bytes, value: np.ndarray) -> bytes:
    dims = b"".join(_number(_DIMS << 3) + _number(long) for long in value.shape)
    kind = _number(_TYPE << 3) + _number(_TYPES[value.dtype])
    return dims + kind + _field(_NAME, name) + _field(_RAW, value.tobytes())


def _inside(body: bytes, wanted: int) -> bytes:
    return next((inner for field, _, inner in _fields(body) if field == wanted), b"")


def _fields(body: bytes) -> Iterator[Field]:
    """Number, kind and what is in it, as it stands there."""
    at = 0
    while at < len(body):
        key, at = _read(body, at)
        kind, begins = key & 7, at
        if kind == _BYTES:
            long, begins = _read(body, at)
            at = begins + long
        elif kind == 0:
            _, at = _read(body, at)
        else:
            at += {1: 8, 5: 4}[kind]
        yield key >> 3, kind, body[begins:at]


def _written(field: int, kind: int, body: bytes) -> bytes:
    if kind == _BYTES:
        return _field(field, body)
    return _number(field << 3 | kind) + body


def _field(field: int, body: bytes) -> bytes:
    return _number(field << 3 | _BYTES) + _number(len(body)) + body


def _read(body: bytes, at: int) -> tuple[int, int]:
    """A number of as many bytes as it needs, and where it ends."""
    value = shift = 0
    while True:
        byte = body[at]
        value, at, shift = value | (byte % _GOES_ON) << shift, at + 1, shift + 7
        if byte < _GOES_ON:
            return value, at


def _number(value: int) -> bytes:
    out = bytearray()
    while value >= _GOES_ON:
        out.append(value % _GOES_ON + _GOES_ON)
        value >>= 7
    return bytes([*out, value])
