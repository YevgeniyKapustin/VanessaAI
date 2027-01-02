"""The map of a world as it is written down."""

from __future__ import annotations

import json
from typing import Any

from ..cortex.bearings import Spot, Stand
from .landmark import Thing, without_doubles
from .world import World


def written(world: World) -> str:
    kept = {
        "things": [_thing(thing) for thing in world.things],
        **{name: [*map(_short, spots)] for name, spots in world.floor.grounds()},
        "entry": _stand(world.entry),
        "stand": _stand(world.stand),
    }
    return json.dumps(kept, ensure_ascii=False)


def read(name: str, text: str) -> World:
    kept = json.loads(text)
    world = World(
        name,
        things=[
            Thing(what, tuple(spot), rough, at, seen, views=[_from(v) for v in views])
            for what, spot, rough, at, seen, views in kept["things"]
        ],
        entry=_from(kept["entry"]),
        stand=_from(kept["stand"]),
    )
    world.things = without_doubles(world.things)
    for which, ground in world.floor.grounds():
        for right, ahead in kept.get(which, ()):
            ground.add((right, ahead))
    return world


def _thing(thing: Thing) -> list[Any]:
    views = [_stand(view) for view in thing.views]
    rough = round(thing.rough, 2)
    return [thing.name, _short(thing.spot), rough, thing.at, thing.seen, views]


def _short(spot: Spot) -> list[float]:
    return [round(spot[0], 2), round(spot[1], 2)]


def _stand(stand: Stand | None) -> list[float] | None:
    return [round(stand.heading, 1), *_short(stand.place)] if stand else None


def _from(kept: list[float] | None) -> Stand | None:
    return Stand(kept[0], (kept[1], kept[2])) if kept else None
