"""Finish a reply the way she writes: no long dash, no final period, no name."""

import re

from ...core.code_fences import map_outside_fences as _map_outside_fences

# A lone short word («ok», «hm») stays as she wrote it, in any language.
_SHORT_WORD = re.compile(r"^(?:[^\W\d_]{1,3}|\.\.\.)$")
# A Latin word keeps its case: `npm`, a link or a file name does not work or looks
# wrong with a capital, and a bare command cannot be told from a sentence.
_SENTENCE_START = re.compile(r"(^|[.!?…]\s+|\.{3}\s+)(?![a-zA-Z])([^\W\d_])")


def capitalize_sentences(text: str) -> str:
    stripped = text.strip()
    if not stripped or _SHORT_WORD.match(stripped):
        return stripped
    return _map_outside_fences(stripped, _capitalize_prose)


def _capitalize_prose(text: str) -> str:
    if not text:
        return text

    def repl(match: re.Match[str]) -> str:
        return match.group(1) + match.group(2).upper()

    return _SENTENCE_START.sub(repl, text)


# Not the last word of a command: `git add .`, `cd ..`.
_TRAILING_PERIODS = re.compile(r"(?<![\s.])\.+$")

_ADDRESS_SEPARATOR = r"(?:,|:|…|\.\.\.|—)"
_ADDRESS_WRAP = r"[«„“\"'»”']?"
_DIGITS_ONLY = re.compile(r"^\d+$")
_MIN_NAME_TOKEN_LEN = 3


def _sender_name_tokens(sender_name: str) -> list[str]:
    """Split a display name into the tokens she might address the person by.

    Handles names like ``"Alex (Fox)"`` -> ``["Alex", "Fox"]``.
    Numeric-only tokens (ids in place of a name) are ignored.
    """
    tokens: list[str] = []
    for token in re.split(r"[\s(),«»\"'„“\-]+", sender_name):
        cleaned = token.strip(".,;:!?")
        if len(cleaned) >= _MIN_NAME_TOKEN_LEN and not _DIGITS_ONLY.match(cleaned):
            tokens.append(cleaned)
    return tokens


def _leading_address_pattern(name: str) -> re.Pattern[str]:
    """Regex matching an opening name-address like ``«Alex, ...`` / ``Alex: ...``."""
    core = re.escape(name)
    return re.compile(
        rf"^\s*{_ADDRESS_WRAP}{core}{_ADDRESS_WRAP}\s*{_ADDRESS_SEPARATOR}\s*",
        re.IGNORECASE,
    )


def _strip_first_address(stripped: str, sender_name: str) -> str:
    for token in _sender_name_tokens(sender_name):
        match = _leading_address_pattern(token).match(stripped)
        if match is None:
            continue
        # Never return an empty reply: if the whole text was just the name,
        # keep it as-is rather than sending an empty message.
        result = stripped[match.end() :].strip()
        return result or stripped
    return stripped


def strip_leading_address(text: str, sender_name: str | None = None) -> str:
    """Remove a leading name-address from a reply (e.g. «Alex, …»).

    The persona must not call the addressee by name — who she's talking to is
    obvious from the reply/quote context. Enforced here deterministically (in
    addition to the prompt) so a reply never opens with the sender's name.
    Only a genuine address prefix (name followed by a comma/colon/ellipsis) is
    stripped; a name used as a sentence subject ("Alex knows...") is kept.
    """
    if not sender_name or not text:
        return text
    stripped = text.strip()
    if not stripped:
        return stripped
    return _strip_first_address(stripped, sender_name)


_LONG_DASHES = str.maketrans({"\u2014": "-", "\u2013": "-"})


def plain_dashes(text: str) -> str:
    """Chat does not type long dashes: a hyphen stands in their place."""
    return _map_outside_fences(text, lambda part: part.translate(_LONG_DASHES))


def strip_trailing_periods(text: str) -> str:
    """Remove the trailing period(s) of a reply.

    The persona avoids a period at the very end of a message. The rule is
    enforced here instead of in the prompt so the model doesn't spend its
    attention budget on punctuation. An intentional ellipsis ('...') is kept.
    """
    stripped = text.rstrip()
    if not stripped or stripped.endswith("..."):
        return stripped
    return _TRAILING_PERIODS.sub("", stripped)


def polish(text: str, sender_name: str | None = None) -> str:
    """One chat block, ready to send."""
    return polish_aloud(strip_trailing_periods(text), sender_name)


def polish_aloud(text: str, sender_name: str | None = None) -> str:
    """One sentence for her voice: it needs the period to know where it ends."""
    plain = plain_dashes(strip_leading_address(text, sender_name))
    return capitalize_sentences(plain)
