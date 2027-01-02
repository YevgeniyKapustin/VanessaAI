"""What is said near her, in words: by Hermes' own transcription, while it is still said."""

from __future__ import annotations

import asyncio
import io
import logging
import re
import tempfile
import wave
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# The sound of a phrase, as her body sends it.
_RATE, _SAMPLE = 16000, 2
# The last words come so soon after the end, or the first way has failed.
_LAST = 2.0
# A sound that is no speech: (music), [laughter].
_SOUND = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")


class Phrase:
    """What somebody is saying, piece by piece."""

    def __init__(self, *, over_hers: bool = False) -> None:
        """``over_hers``: she was speaking herself when it began."""
        self.over_hers = over_hers
        self.sound = bytearray()
        self._pieces: asyncio.Queue[bytes | None] = asyncio.Queue()

    def add(self, piece: bytes) -> None:
        self.sound += piece
        self._pieces.put_nowait(piece)

    def end(self) -> None:
        self._pieces.put_nowait(None)

    async def next(self) -> bytes | None:
        """None: they have fallen silent."""
        return await self._pieces.get()


async def words(phrase: Phrase, tongue: str) -> str:
    """Empty when nobody said anything. ``tongue``: the language they talk in, if known."""
    live = await asyncio.to_thread(_opened, tongue)
    while (piece := await phrase.next()) is not None:
        if live is not None:
            live.push_audio(piece)
    said = await asyncio.to_thread(_last, live) if live else None
    if said is None:
        said = await _of_file(bytes(phrase.sound))
    # A slash in front would be a command to Hermes, and nobody says one aloud.
    return " ".join(_SOUND.sub(" ", said).split()).lstrip("/ ")


def _opened(tongue: str) -> Any:
    """None: this kind of transcription takes only whole phrases."""
    from speech.transcription.streaming import open_streaming_session
    from speech.transcription.transcriber import _load_stt_config

    # A language the owner has set himself goes first.
    config = _load_stt_config()
    hinted = {**config, "language": config.get("language") or tongue}
    return open_streaming_session(stt_config=hinted, purpose="conversation")


def _last(live: Any) -> str | None:
    """None: it has heard nothing it is sure of."""
    done = live.finalize(timeout=_LAST)
    if done["success"]:
        return done["transcript"]
    logger.info("the last words did not come: %s", done["error"])
    return live.partial_transcript() or None


async def _of_file(sound: bytes) -> str:
    path = await asyncio.to_thread(_kept, sound)
    try:
        return await _transcribed(path)
    finally:
        await asyncio.to_thread(path.unlink, missing_ok=True)


async def _transcribed(path: Path) -> str:
    from gateway.run_inbound_transcription import transcribe_one_clip

    try:
        said, _note = await transcribe_one_clip(str(path))
    except Exception:
        logger.warning("what was said was not heard", exc_info=True)
        return ""
    return said or ""


def _kept(sound: bytes) -> Path:
    whole = io.BytesIO()
    with wave.open(whole, "wb") as clip:
        clip.setnchannels(1)
        clip.setsampwidth(_SAMPLE)
        clip.setframerate(_RATE)
        clip.writeframes(sound)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as file:
        file.write(whole.getvalue())
    return Path(file.name)
