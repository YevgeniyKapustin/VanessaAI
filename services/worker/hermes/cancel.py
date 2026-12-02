"""Match a Telegram cancellation to its request and check Hermes' outcome."""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import Literal

from services.worker.hermes.payload import SUPPORTED_CHANNEL, HermesAsk, _as_int
from vanessa.contracts.messages import TaskMessage
from vanessa.contracts.outbound import OutboundMessage
from vanessa.core.question_stems import question_stems
from vanessa.infrastructure.hermes import HermesClient, HermesUnavailableError

logger = logging.getLogger(__name__)
CancelOutcome = Literal["none", "ambiguous", "queued", "stopped", "finished", "unconfirmed"]
_STOPPED = {"cancelled", "interrupted"}
_WORD = re.compile(r"[\w-]+")
_CONFIRM_ATTEMPTS = 4
_START_TIMEOUT = 15.0
_REPLIES: dict[CancelOutcome, str] = {
    "none": "У тебя нет активной задачи Hermes в этом чате.",
    "ambiguous": "Ответь на исходное поручение, чтобы я поняла, какую задачу остановить.",
    "queued": "Сняла задачу с очереди. Hermes ещё не начал её.",
    "stopped": "Остановила задачу в Hermes.",
    "finished": "Задача уже завершилась в Hermes.",
    "unconfirmed": "Не удалось подтвердить остановку задачи в Hermes.",
}


@dataclass(frozen=True, slots=True)
class CancelRequest:
    chat_id: int
    message_id: int
    sender_id: int
    reply_to_message_id: int | None
    reply_to_bot: bool
    target: str

    @classmethod
    def from_task(cls, task: TaskMessage) -> "CancelRequest | None":
        payload = task.payload
        chat_id = _as_int(payload.get("telegram_chat_id"))
        message_id = _as_int(payload.get("telegram_message_id"))
        sender_id = _as_int(payload.get("sender_telegram_id"))
        if not chat_id or not message_id or not sender_id:
            return None
        return cls(
            chat_id,
            message_id,
            sender_id,
            _as_int(payload.get("reply_to_message_id")),
            payload.get("reply_to_bot") is True,
            str(payload.get("target") or ""),
        )


@dataclass(slots=True)
class RunControl:
    ask: HermesAsk
    starting: bool = False
    run_id: str | None = None
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    may_publish: asyncio.Event = field(default_factory=asyncio.Event)

    def __post_init__(self) -> None:
        self.may_publish.set()

    def started(self, run_id: str) -> None:
        self.run_id = run_id
        self.ready.set()


def _belongs_to_request(control: RunControl, request: CancelRequest) -> bool:
    ask = control.ask
    return (
        ask.telegram_chat_id == request.chat_id
        and ask.sender_telegram_id == request.sender_id
        and (ask.telegram_message_id is None or ask.telegram_message_id < request.message_id)
    )


def _matches_subject(target: str, ask: HermesAsk) -> bool:
    expected = _subject_tokens(target)
    return bool(expected) and expected <= _subject_tokens(f"{ask.question} {ask.user_message}")


def _subject_tokens(text: str) -> frozenset[str]:
    tokens = _WORD.findall(text.casefold())
    return question_stems(text) | {
        token for token in tokens if any(char.isdecimal() for char in token)
    }


def _select(
    request: CancelRequest, jobs: dict[asyncio.Task, RunControl]
) -> list[tuple[asyncio.Task, RunControl]]:
    owned = [
        (job, control) for job, control in jobs.items()
        if not job.done() and _belongs_to_request(control, request)
    ]
    if request.reply_to_message_id is not None and not request.reply_to_bot:
        return [pair for pair in owned if pair[1].ask.telegram_message_id == request.reply_to_message_id]
    if request.target:
        return [pair for pair in owned if _matches_subject(request.target, pair[1].ask)]
    return owned


async def _stop_and_confirm(client: HermesClient, run_id: str) -> CancelOutcome:
    if (await client.get_run(run_id)).is_terminal:
        return "finished"
    await client.stop_run(run_id)
    for _ in range(_CONFIRM_ATTEMPTS):
        state = await client.get_run(run_id)
        if state.is_terminal:
            return "stopped" if state.status in _STOPPED else "finished"
        await asyncio.sleep(0.5)
    return "unconfirmed"


class HermesCancellation:
    def __init__(self, client: HermesClient, broker, stream: str) -> None:
        self._client = client
        self._broker = broker
        self._stream = stream

    async def handle(self, request: CancelRequest, jobs: dict[asyncio.Task, RunControl]) -> None:
        matches = _select(request, jobs)
        if not matches:
            outcome: CancelOutcome = "none"
        elif len(matches) > 1:
            outcome = "ambiguous"
        else:
            outcome = await self._cancel(*matches[0])
        logger.info("hermes_cancel chat_id=%s outcome=%s", request.chat_id, outcome)
        await self._broker.publish(
            self._stream,
            OutboundMessage(
                channel=SUPPORTED_CHANNEL,
                telegram_chat_id=request.chat_id,
                reply_to_message_id=request.message_id,
                source="hermes_cancel",
                text=_REPLIES[outcome],
            ),
        )

    async def _cancel(self, job: asyncio.Task, control: RunControl) -> CancelOutcome:
        control.may_publish.clear()
        try:
            outcome = await self._cancel_running(control) if control.starting else "queued"
            if outcome in {"queued", "stopped"}:
                job.cancel()
                await asyncio.gather(job, return_exceptions=True)
            return outcome
        finally:
            control.may_publish.set()

    async def _cancel_running(self, control: RunControl) -> CancelOutcome:
        try:
            async with asyncio.timeout(_START_TIMEOUT):
                await control.ready.wait()
                if control.run_id is None:
                    return "unconfirmed"
                return await _stop_and_confirm(self._client, control.run_id)
        except (TimeoutError, HermesUnavailableError):
            return "unconfirmed"
