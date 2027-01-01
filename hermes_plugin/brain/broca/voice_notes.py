"""Her voice notes: the words of one, and the note itself on its way to the chat.

Hermes records it. Were it left to send it too, nobody would tell her that it went or
under what id: she would not know later what she has said aloud, nor see a reaction to
it. So her body sends it, as it does a picture.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

from ...spinal_cord.body import VoiceNote
from ...spinal_cord.outbox import Outbox
from ..hippocampus.journal import Journal
from ..thalamus.turns import Turn, Turns
from .speech import Speech

logger = logging.getLogger(__name__)

TOOL = "text_to_speech"
_NO_WORDS = "No words came for the voice note: answer in writing."
_GOES = "It goes with your answer by itself."
_TIMEOUT = 12.0
_AS_VOICE, _FILE = "[[audio_as_voice]]", "MEDIA:"
# What the voice performs and does not say: [laughs].
_ACTED = re.compile(r"\s*\[[^\[\]\n]*\]")


class VoiceNotes:
    def __init__(
        self, speech: Speech, turns: Turns, outbox: Outbox, journal: Journal
    ) -> None:
        self._speech = speech
        self._turns = turns
        self._outbox = outbox
        self._journal = journal

    def find_words(self, args: Any) -> dict | None:
        """``pre_tool_call``: they are found in the same place as the written ones."""
        messages = [turn.message for turn in self._turns.waiting()]
        point = str((args or {}).get("text") or "")
        if not messages or not point:
            return None
        words = self._speech.aloud(point, messages)
        if words is None:
            return {"action": "block", "message": _NO_WORDS}
        return {"action": "modify", "args": {"text": words}}

    def on_result(
        self, tool_name: str = "", args: Any = None, result: Any = None, **_: Any
    ) -> str | None:
        """``transform_tool_result``: a recorded note is hers to send, not Hermes'."""
        made = _read(result) if tool_name == TOOL else {}
        files = made.get("file_paths") or [made.get("file_path")]
        if not made.get("success") or not all(files):
            return None
        words = _ACTED.sub("", str((args or {}).get("text") or "")).strip()
        # A long one comes in several files.
        notes = [VoiceNote(files[0], words), *(VoiceNote(file) for file in files[1:])]
        for note in notes:
            self._outbox.keep(note)
        turn = self._turns.current()
        if turn is None:
            return None
        turn.aloud.extend(notes)
        made.pop("media_tag", None)
        return json.dumps({**made, "note": _GOES}, ensure_ascii=False)

    def send(self, turn: Turn) -> str:
        """Runs on the agent's thread. What did not go is named for Hermes to send."""
        waiting = [note for note in turn.aloud if not note.gone]
        left = [note for note in waiting if not self._play(turn, note)]
        for note in left:
            self._journal.add_own(turn.message.chat_id, note.text)
        files = (f"{_FILE}{note.file}" for note in left)
        return "\n".join((_AS_VOICE, *files)) if left else ""

    def _play(self, turn: Turn, note: VoiceNote) -> bool:
        future = asyncio.run_coroutine_threadsafe(self._say(turn, note), turn.loop)
        try:
            return future.result(_TIMEOUT)
        except TimeoutError:
            # Still on its way: sent by Hermes too, it would come twice.
            return True

    async def _say(self, turn: Turn, note: VoiceNote) -> bool:
        try:
            message_id = await turn.body.play(note.file)
        except Exception:
            logger.warning("a voice note was not sent", exc_info=True)
            return False
        if message_id is None:
            logger.warning("a voice note was not sent")
            return False
        note.gone = True
        self._journal.add_own(turn.message.chat_id, note.text, message_id or None)
        return True


def without_notes(text: str, turn: Turn) -> str:
    """She may name the file herself: it goes once."""
    if not turn.aloud:
        return text
    for note in turn.aloud:
        text = text.replace(f"{_FILE}{note.file}", "")
    return text.replace(_AS_VOICE, "").strip()


def _read(result: Any) -> dict:
    try:
        made = json.loads(result)
    except (TypeError, ValueError):
        return {}
    return made if isinstance(made, dict) else {}
