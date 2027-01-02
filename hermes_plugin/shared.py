"""What all her chats share, whatever way they reach her: she is one person."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import tzinfo
from typing import Any

from .brain.accumbens.log import InitiativeLog
from .brain.accumbens.outcomes import Outcomes
from .brain.amygdala.feelings import Feelings
from .brain.brainstem.standstill import Standstill
from .brain.broca.speech import Speech
from .brain.cingulate.stream import Stream
from .brain.cortex.context import TurnContext
from .brain.cortex.inside import Inside
from .brain.cortex.llm import Writer
from .brain.cortex.space import Space
from .brain.hippocampus.answers import Answers
from .brain.hippocampus.days import Days
from .brain.hippocampus.journal import Journal
from .brain.hippocampus.recall import Recall
from .brain.hippocampus.reminded import Reminded
from .brain.hippocampus.worlds import Worlds
from .brain.hypothalamus.tiredness import Tiredness
from .brain.hypothalamus.zone import chat_zone
from .brain.motor_cortex.stickers import Stickers
from .brain.motor_cortex.vpn import Lease, build_lease
from .brain.occipital.photos import Album
from .brain.occipital.sight import Sight
from .brain.prefrontal.mind import Mind
from .brain.prefrontal.schedule import Posts
from .brain.temporal.people import Archive
from .brain.temporal.talk import Talk
from .config.settings import Settings
from .db import Database
from .spinal_cord.outbox import Outbox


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
    album: Album
    writer: Writer
    stickers: Stickers
    speech: Speech
    context: TurnContext
    recall: Recall
    standstill: Standstill
    lease: Lease | None


def build_shared(llm: Any, settings: Settings) -> Shared:
    from plugins.plugin_storage import plugin_data_dir, plugin_db

    db, zone = Database(plugin_db("vanessa")), chat_zone(settings.timezone)
    journal, archive, days = Journal(db), Archive(db), Days(db)
    writer, talk, stickers = Writer(llm), Talk(db, journal), Stickers()
    worlds = Worlds(db)
    album = Album(db, plugin_data_dir("vanessa") / "photos", writer.describe)
    inside = Inside(
        db=db,
        zone=zone,
        days=days,
        feelings=Feelings(db, zone),
        outcomes=Outcomes(db, zone),
        tiredness=Tiredness(db, zone),
        stream=Stream(db, zone),
        mind=Mind(db, zone),
        said=InitiativeLog(db),
        reminded=Reminded(),
        space=Space(Sight(writer.glance, album.take, worlds), worlds),
    )
    recall = Recall(db, journal, archive, zone, days)
    outbox, owner = Outbox(journal), min(settings.owner_ids, default=0)
    return Shared(
        db=db,
        zone=zone,
        journal=journal,
        archive=archive,
        posts=Posts(db, zone),
        inside=inside,
        outbox=outbox,
        answers=Answers(db),
        album=album,
        writer=writer,
        stickers=stickers,
        speech=Speech(llm, talk, inside, stickers),
        context=TurnContext(journal, talk, recall, album, inside),
        recall=recall,
        standstill=Standstill(db, journal, outbox.post, owner),
        lease=build_lease(db),
    )
