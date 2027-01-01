"""The way of the last messages through her, step by step, as it really went."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from ...brain.hippocampus import trace_store
from ...brain.prefrontal.thought import Thought, read
from .base import Row, Scan, clip

_SHOWN = 8
_HEARD = """
SELECT id, chat_id, message_id, sender_name, text, created_at, replied, reason, called
FROM messages WHERE role = 'user' AND (reason LIKE 'look%' OR reason = 'owner_only')
ORDER BY id DESC LIMIT ?
"""
_WENT = """
SELECT text, created_at FROM messages
WHERE chat_id = ? AND role = 'assistant' AND id > ? ORDER BY id LIMIT 1
"""
# The thought and the words of one answer are kept within so many seconds.
_TOGETHER = 10
_THOUGHT = """
SELECT session_id, whole, sent_at FROM answers
WHERE ABS(sent_at - ?) < ? ORDER BY ABS(sent_at - ?) LIMIT 1
"""
_TURN = """
SELECT role, tool_name, COALESCE(NULLIF(reasoning, ''), reasoning_content) FROM messages
WHERE session_id = ? AND timestamp BETWEEN ? AND ? ORDER BY id
"""
# The first step is over by then.
_FIRST_STEP = 120
_FELT_IN = {
    trace_store.FELT: "amygdala",
    trace_store.CAME_OUT: "reward",
    trace_store.SLIPPED: "cingulate",
}


@dataclass(frozen=True, slots=True)
class _Heard:
    id: int
    chat_id: int
    message_id: int | None
    who: str
    text: str
    at: float
    replied: int
    reason: str
    called: int | None


def signals(scan: Scan) -> list[Row]:
    found = [_Heard(*row) for row in scan.db.rows(_HEARD, _SHOWN)]
    return [_signal(scan, one) for one in found]


def _signal(scan: Scan, heard: _Heard) -> Row:
    steps = [
        _step("spinal", "came", clip(heard.text, 400), who=heard.who),
        _step("thalamus", _noticed(heard)),
        *_stirred(scan, heard),
        *_looked(scan, heard),
        *_answered(scan, heard),
    ]
    return {
        "id": heard.id,
        "who": heard.who,
        "text": clip(heard.text, 160),
        "at": heard.at,
        "replied": bool(heard.replied),
        "steps": steps,
        **scan.place(heard.chat_id),
    }


def _step(region: str, key: str, text: str = "", **more: object) -> Row:
    return {"region": region, "key": key, "text": text, **more}


def _noticed(heard: _Heard) -> str:
    """Why it reached her: what did not is told by the thalamus."""
    if heard.reason == "owner_only":
        return heard.reason
    return "called" if heard.called else "caught"


def _stirred(scan: Scan, heard: _Heard) -> Iterator[Row]:
    found = trace_store.select(
        scan.db,
        "chat_id = ? AND at BETWEEN ? AND ? ORDER BY id",
        heard.chat_id,
        heard.at,
        heard.at + _FIRST_STEP,
    )
    for one in found:
        if one.name == heard.who and heard.text.startswith(one.said[:80]):
            more = {"strength": one.strength, "sign": one.sign}
            yield _step(_FELT_IN[one.kind], one.kind, one.what, **more)


def _looked(scan: Scan, heard: _Heard) -> Iterator[Row]:
    if not heard.reason.startswith("look_"):
        return
    rows = scan.db.rows(
        "SELECT text FROM messages WHERE chat_id = ? AND role = 'reaction' "
        "AND sender_id IS NULL AND reply_to_message_id = ? LIMIT 1",
        heard.chat_id,
        heard.message_id,
    )
    yield _step("basal", heard.reason, rows[0][0] if rows else "")


def _answered(scan: Scan, heard: _Heard) -> Iterator[Row]:
    went = scan.db.rows(_WENT, heard.chat_id, heard.id) if heard.replied else []
    if not went:
        return
    words, at = went[0]
    kept = scan.db.rows(_THOUGHT, at, _TOGETHER, at)
    if kept:
        session, whole, sent = kept[0]
        yield from _worked(scan, session, heard.at, sent)
        yield from _thought(read(whole))
    yield _step("broca", "words", clip(words))
    yield _step("spinal", "went", took=round(at - heard.at))


def _worked(scan: Scan, session: str, since: float, until: float) -> Iterator[Row]:
    turn = scan.turns.rows(_TURN, session, since, until + _TOGETHER)
    reasoned = [text for role, _, text in turn if role == "assistant" and text]
    tools = [name for role, name, _ in turn if role == "tool" and name]
    if reasoned:
        yield _step("cortex", "reasoned", clip(reasoned[-1]))
    if tools:
        yield _step(
            "motor", "tools", tools=list(dict.fromkeys(tools)), count=len(tools)
        )


def _thought(thought: Thought) -> Iterator[Row]:
    if thought.bare:
        return
    ahead = [line.what for line in thought.ahead]
    waiting = [line.what for line in thought.waiting]
    held = {"doing": thought.doing or "", "mean": ahead, "wait": waiting}
    yield _step("prefrontal", "point", clip(thought.point), **held)
