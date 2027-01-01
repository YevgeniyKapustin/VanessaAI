"""What a message brought back to her, in her own words, until she answers it.

She names it in the first short step on the message (`basal_ganglia/look.md`,
`amygdala/stir.md`), and her turn looks for the memories by these words.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Sequence

from ...core.side_lines import take_line
from ...spinal_cord.signal import Signal

_WORD = "REMINDS"
_LENGTH = 300
_MAX_MESSAGES = 256


class Reminded:
    def __init__(self) -> None:
        self._words: OrderedDict[tuple[int, int], str] = OrderedDict()

    def take(self, message: Signal, answer: str) -> tuple[str, str]:
        """Keeps what the first step says came back; the answer without that line."""
        rest, words = take_line(answer, _WORD, _LENGTH)
        if words and message.message_id is not None:
            self._words[(message.chat_id, message.message_id)] = words
        while len(self._words) > _MAX_MESSAGES:
            self._words.popitem(last=False)
        return rest, words

    def of(self, messages: Sequence[Signal]) -> str:
        """Her words for all of these messages."""
        keys = [(item.chat_id, item.message_id) for item in messages]
        return " ".join(self._words[key] for key in keys if key in self._words)
