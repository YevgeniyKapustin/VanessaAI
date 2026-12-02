import asyncio

import pytest

from services.worker.hermes import HermesAskHandler
from tests.worker.hermes_fakes import (
    CHAT_ID,
    MESSAGE_ID,
    FakeBroker,
    FakeClient,
    FakeCompleter,
    ask_task,
    make_runner,
)
from vanessa.contracts.messages import TaskKind, TaskMessage
from vanessa.infrastructure.hermes import HermesUnavailableError

SENDER = 123


class ActiveHermes(FakeClient):
    def __init__(self, *, stop_fails: bool = False):
        super().__init__(status="running")
        self.started_run = asyncio.Event()
        self.stop_fails = stop_fails

    async def get_run(self, run_id):
        self.started_run.set()
        return await super().get_run(run_id)

    async def stop_run(self, run_id):
        if self.stop_fails:
            raise HermesUnavailableError("down")
        await super().stop_run(run_id)
        self.status = "cancelled"


def _cancel_task(sender=SENDER, **overrides):
    return TaskMessage(
        task=TaskKind.HERMES_CANCEL,
        payload={
            "telegram_chat_id": CHAT_ID,
            "telegram_message_id": MESSAGE_ID + 10,
            "sender_telegram_id": sender,
            **overrides,
        },
    )


@pytest.mark.parametrize(
    ("sender", "stop_fails", "expected_stops", "expected_text"),
    [
        (SENDER, False, ["run-1"], "Остановила задачу в Hermes."),
        (SENDER, True, [], "Не удалось подтвердить остановку задачи в Hermes."),
        (SENDER + 1, False, [], "У тебя нет активной задачи Hermes в этом чате."),
    ],
)
async def test_cancel_reports_the_actual_outcome(
    sender, stop_fails, expected_stops, expected_text
):
    broker = FakeBroker()
    client = ActiveHermes(stop_fails=stop_fails)
    runner = make_runner(client, FakeCompleter("[answer]\nрезультат"), broker)
    handler = HermesAskHandler(runner, max_parallel=1)
    try:
        await handler.handle(ask_task(sender_telegram_id=SENDER))
        await asyncio.wait_for(client.started_run.wait(), timeout=1)
        await handler.handle(_cancel_task(sender))

        assert client.stopped == expected_stops
        [(_, message)] = broker.published
        assert message.text == expected_text
        assert message.reply_to_message_id == MESSAGE_ID + 10
    finally:
        await handler.aclose()


async def test_two_requests_require_a_target_and_a_queued_request_never_starts():
    broker = FakeBroker()
    client = ActiveHermes()
    runner = make_runner(client, FakeCompleter("[answer]\nрезультат"), broker)
    handler = HermesAskHandler(runner, max_parallel=1)
    queued_id = MESSAGE_ID + 1
    try:
        await handler.handle(ask_task(sender_telegram_id=SENDER))
        await asyncio.wait_for(client.started_run.wait(), timeout=1)
        await handler.handle(
            ask_task(
                sender_telegram_id=SENDER, telegram_message_id=queued_id,
                question="Проверь отчёт по счетам",
            )
        )
        await handler.handle(_cancel_task())
        assert "Ответь на исходное поручение" in broker.published[-1][1].text
        assert client.stopped == []

        await handler.handle(_cancel_task(reply_to_message_id=queued_id))
        assert "Сняла задачу с очереди" in broker.published[-1][1].text
        assert handler.job_count == 1
        assert len(client.started) == 1
        assert client.stopped == []
    finally:
        await handler.aclose()
