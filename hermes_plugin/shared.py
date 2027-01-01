"""What all her chats share, whatever way they reach her: she is one person."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import tzinfo
from typing import Any

from .config.settings import Settings
from .cortex.context import TurnContext
from .cortex.llm import Writer
from .db import Database
from .hippocampus.answers import Answers
from .hippocampus.diary import Diary
from .hippocampus.journal import Journal
from .hypothalamus.zone import chat_zone
from .motor_cortex.vpn import Lease, build_lease
from .occipital.photos import Album
from .prefrontal.awaited import Awaited
from .prefrontal.plans import Plans
from .prefrontal.schedule import Posts
from .spinal_cord.outbox import Outbox
from .temporal.people import Archive
from .temporal.talk import Talk


@dataclass(frozen=True, slots=True)
class Shared:
    db: Database
    zone: tzinfo
    journal: Journal
    archive: Archive
    posts: Posts
    plans: Plans
    awaited: Awaited
    outbox: Outbox
    answers: Answers
    diary: Diary
    album: Album
    writer: Writer
    context: TurnContext
    lease: Lease | None


def build_shared(llm: Any, settings: Settings) -> Shared:
    from plugins.plugin_storage import plugin_data_dir, plugin_db

    db, zone = Database(plugin_db("vanessa")), chat_zone(settings.timezone)
    journal, archive, diary = Journal(db), Archive(db), Diary(zone)
    plans, awaited = Plans(db, zone), Awaited(db, zone)
    writer = Writer(llm)
    album = Album(db, plugin_data_dir("vanessa") / "photos", writer.describe)
    talk = Talk(db, journal)
    return Shared(
        db=db,
        zone=zone,
        journal=journal,
        archive=archive,
        posts=Posts(db, zone),
        plans=plans,
        awaited=awaited,
        outbox=Outbox(journal),
        answers=Answers(db),
        diary=diary,
        album=album,
        writer=writer,
        context=TurnContext(journal, talk, archive, zone, album, diary, plans, awaited),
        lease=build_lease(db),
    )
