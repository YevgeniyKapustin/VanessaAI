"""In which language they talk: a short word is heard in the language of the talk.

Without that «подойди» said in half a second was heard as a Portuguese word (seen live,
2027-01-02).
"""

from __future__ import annotations

import re

_CYRILLIC, _LATIN = (
    re.compile("[а-яё]", re.IGNORECASE),
    re.compile("[a-z]", re.IGNORECASE),
)
# Letters Russian does not have.
_UKRAINIAN = re.compile("[іїєґ]", re.IGNORECASE)
# Fewer letters than these tell nothing.
_LEAST = 20


def tongue(talk: str) -> str:
    """Its code; empty: not to be told by the letters, which Latin ones never do."""
    letters = len(_CYRILLIC.findall(talk))
    if letters < _LEAST or letters < len(_LATIN.findall(talk)):
        return ""
    return "uk" if _UKRAINIAN.search(talk) else "ru"
