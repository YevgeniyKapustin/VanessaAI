"""How a voice message of Telegram is heard: by Hermes' own transcription.

Paid once: the words are left where Hermes' own mention gate leaves them, and her
turn takes them from there. Whatever of that is missing, nothing is transcribed.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import nullcontext
from functools import partial
from typing import Any

logger = logging.getLogger(__name__)


def way_to_hear(event: Any, gateway: Any) -> Callable[[], Awaitable] | None:
    """None for all but a voice message: a song or a file is not listened to."""
    if event.message_type.value != "voice":
        return None
    path = _clip(event)
    return path and partial(_said, event, gateway, path)


async def known(event: Any, said: str) -> None:
    """The words of the voice message a written one answers: heard once already, her
    turn does not pay for them again."""
    path = _clip(event) if event.message_type.value == "text" and said else None
    if path is None:
        return
    try:
        from gateway.run_inbound_transcription import remember_gate_transcript

        await asyncio.to_thread(remember_gate_transcript, path, said)
    except Exception:
        logger.warning("a quoted voice message is heard again", exc_info=True)


def _clip(event: Any) -> str | None:
    """Its own comes first, one it answers after it."""
    clips = zip(event.media_urls, event.media_types, strict=False)
    return next((url for url, kind in clips if kind.startswith("audio/")), None)


async def _said(event: Any, gateway: Any, path: str) -> str | None:
    """None leaves the placeholder, and her turn hears as Hermes does by itself."""
    try:
        return await _transcribed(event, gateway, path)
    except Exception:
        logger.warning("a voice message was not heard", exc_info=True)
        return None


async def _transcribed(event: Any, gateway: Any, path: str) -> str | None:
    # Busy: Hermes may have transcribed this very event already.
    done = getattr(event, "_gateway_pending_stt_transcripts", None)
    if done:
        return done[0]
    authorized = getattr(gateway, "_is_user_authorized_for_source", None)
    if authorized and not authorized(event.source):
        return None
    scope = getattr(gateway, "_async_profile_scope_for_source", None)
    async with scope(event.source) if scope else nullcontext():
        return await _once(gateway, path)


async def _once(gateway: Any, path: str) -> str | None:
    from gateway import run_inbound_transcription as hermes
    from speech.transcription.transcriber import is_stt_enabled

    # Without it her turn would pay for the same words again.
    keep = hermes.remember_gate_transcript
    enabled = hermes.stt_enabled_for_turn(gateway)
    if not (enabled and await asyncio.to_thread(is_stt_enabled)):
        return None
    # The adapter's spoken mention gate may have paid for it.
    take = getattr(hermes, "_take_gate_transcript", None)
    said = take and await asyncio.to_thread(take, path)
    if not said:
        said, _note = await hermes.transcribe_one_clip(path)
    if said:
        await asyncio.to_thread(keep, path, said)
    return said
