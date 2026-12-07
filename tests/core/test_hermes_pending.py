"""Running lookups per chat and sender, until the result is posted."""

from vanessa.core.hermes_pending import MAX_PER_CHAT, PendingLookups

CHAT_ID = -100
SENDER = 5
OTHER = 6


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _pending(clock: Clock | None = None) -> PendingLookups:
    return PendingLookups(window_seconds=600, clock=clock or Clock())


def test_sender_sees_only_own_lookups_with_age() -> None:
    clock = Clock()
    pending = _pending(clock)
    pending.note(CHAT_ID, message_id=1, sender_id=SENDER, question=" почему CRM? ")
    pending.note(CHAT_ID, message_id=2, sender_id=OTHER, question="что с релизом?")
    clock.now += 90

    [lookup] = pending.for_sender(CHAT_ID, SENDER)

    assert (lookup.message_id, lookup.question, lookup.age_seconds) == (1, "почему CRM?", 90)
    assert pending.for_sender(CHAT_ID + 1, SENDER) == ()


def test_posted_result_finishes_its_request_only() -> None:
    pending = _pending()
    pending.note(CHAT_ID, message_id=1, sender_id=SENDER, question="a")
    pending.note(CHAT_ID, message_id=2, sender_id=SENDER, question="b")

    pending.finish(CHAT_ID, 1)
    pending.finish(CHAT_ID, None)

    assert [item.message_id for item in pending.for_sender(CHAT_ID, SENDER)] == [2]


def test_cancel_drops_the_senders_lookups() -> None:
    pending = _pending()
    pending.note(CHAT_ID, message_id=1, sender_id=SENDER, question="a")
    pending.note(CHAT_ID, message_id=2, sender_id=OTHER, question="b")

    pending.drop_sender(CHAT_ID, SENDER)

    assert pending.for_sender(CHAT_ID, SENDER) == ()
    assert len(pending.for_sender(CHAT_ID, OTHER)) == 1


def test_lookup_older_than_window_is_gone() -> None:
    clock = Clock()
    pending = _pending(clock)
    pending.note(CHAT_ID, message_id=1, sender_id=SENDER, question="a")
    clock.now += 601

    assert pending.for_sender(CHAT_ID, SENDER) == ()


def test_keeps_newest_per_chat() -> None:
    pending = _pending()
    for message_id in range(MAX_PER_CHAT + 2):
        pending.note(CHAT_ID, message_id=message_id, sender_id=SENDER, question="q")

    kept = [item.message_id for item in pending.for_sender(CHAT_ID, SENDER)]

    assert kept == list(range(2, MAX_PER_CHAT + 2))
