"""No "typing…" in the chat before she decides to speak.

Hermes starts the typing refresh before ``pre_gateway_dispatch`` runs, and
her quick look happens inside that hook. The adapter's own pause (used for
approval waits) holds the indicator back until the look is over.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from ..brainstem.scope import adapter_for

# Two looks may run in one chat at once; typing comes back after the last.
_holds: Counter[tuple[int, str]] = Counter()


@contextmanager
def held(event: Any, gateway: Any) -> Iterator[None]:
    adapter = adapter_for(gateway, event.source)
    pause = getattr(adapter, "pause_typing_for_chat", None)
    if pause is None:
        yield
        return
    chat_id = event.source.chat_id
    key = (id(adapter), str(chat_id))
    _holds[key] += 1
    pause(chat_id)
    try:
        yield
    finally:
        _holds[key] -= 1
        if _holds[key] <= 0:
            del _holds[key]
            adapter.resume_typing_for_chat(chat_id)
