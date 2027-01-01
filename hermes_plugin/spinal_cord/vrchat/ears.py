"""What was said near her, in words: by Hermes' own transcription."""

from __future__ import annotations

import asyncio
import logging
import re
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

# A sound that is no speech: (music), [laughter].
_SOUND = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")


async def words(clip: bytes) -> str:
    """Empty when nobody said anything."""
    path = await asyncio.to_thread(_kept, clip)
    try:
        said = await _transcribed(path)
    finally:
        await asyncio.to_thread(path.unlink, missing_ok=True)
    # A slash in front would be a command to Hermes, and nobody says one aloud.
    return " ".join(_SOUND.sub(" ", said).split()).lstrip("/ ")


async def _transcribed(path: Path) -> str:
    from gateway.run_inbound_transcription import transcribe_one_clip

    try:
        said, _note = await transcribe_one_clip(str(path))
    except Exception:
        logger.warning("what was said was not heard", exc_info=True)
        return ""
    return said or ""


def _kept(clip: bytes) -> Path:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as file:
        file.write(clip)
    return Path(file.name)
