"""What all her chats share, whatever way they reach her: she is one person."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import tzinfo
from typing import Any

from .accumbens.log import InitiativeLog
from .accumbens.outcomes import Outcomes
from .amygdala.feelings import Feelings
from .broca.speech import Speech
from .config.settings import Settings
from .cortex.context import TurnContext
from .cortex.inside import Inside
from .cortex.llm import Writer
from .db import Database
from .hippocampus.answers import Answers
from .hippocampus.diary import Diary
from .hippocampus.journal import Journal
from .hippocampus.plans import Plans
from .hypothalamus.tiredness import Tiredness
from .hypothalamus.zone import chat_zone
from .motor_cortex.stickers import Stickers
from .motor_cortex.vpn import Lease, build_lease
from .occipital.photos import Album
from .prefrontal.mind import Mind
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
    inside: Inside
    outbox: Outbox
    answers: Answers
    diary: Diary
    album: Album
    writer: Writer
    stickers: Stickers
    speech: Speech
    context: TurnContext
    lease: Lease | None


def build_shared(llm: Any, settings: Settings) -> Shared:
    from plugins.plugin_storage import plugin_data_dir, plugin_db

    db, zone = Database(plugin_db("vanessa")), chat_zone(settings.timezone)
    journal, archive, diary = Journal(db), Archive(db), Diary(zone)
    inside = Inside(
        zone=zone,
        diary=diary,
        feelings=Feelings(db, zone),
        outcomes=Outcomes(db, zone),
        tiredness=Tiredness(db),
        plans=Plans(db, zone),
        mind=Mind(db, zone),
        said=InitiativeLog(db),
    )
    writer, talk, stickers = Writer(llm), Talk(db, journal), Stickers()
    album = Album(db, plugin_data_dir("vanessa") / "photos", writer.describe)
    return Shared(
        db=db,
        zone=zone,
        journal=journal,
        archive=archive,
        posts=Posts(db, zone),
        inside=inside,
        outbox=Outbox(journal),
        answers=Answers(db),
        diary=diary,
        album=album,
        writer=writer,
        stickers=stickers,
        speech=Speech(llm, talk, inside, stickers),
        context=TurnContext(journal, talk, archive, album, inside),
        lease=build_lease(db),
    )
