"""The way to a spot on her map, round what stands there or has held her before.

Where she has walked already she walks again sooner than where she has never been.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Iterator

from ..cortex.bearings import Spot
from ..hippocampus.floor import Floor
from .footing import Cell, Footing, line

_STEPS = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]


def route(here: Spot, there: Spot, floor: Floor) -> list[Spot]:
    """The spots where she turns, the last one is ``there``."""
    footing = Footing(here, there, floor)
    if footing.is_free():
        return [there]
    return [*map(footing.spot, _straight(_search(footing), footing)), there]


def _search(footing: Footing) -> list[Cell]:
    """Empty when there is no way round."""
    came: dict[Cell, Cell] = {}
    best, edge = {footing.start: 0.0}, [(0.0, footing.start)]
    while edge and edge[0][1] != footing.aim:
        _, cell = heapq.heappop(edge)
        for near, cost in _next(cell, footing):
            gone = best[cell] + cost
            if gone < best.get(near, math.inf):
                best[near], came[near] = gone, cell
                heapq.heappush(edge, (gone + math.dist(near, footing.aim), near))
    return _back(came, footing.aim) if edge else []


def _next(cell: Cell, footing: Footing) -> Iterator[tuple[Cell, float]]:
    for right, ahead in _STEPS:
        near = (cell[0] + right, cell[1] + ahead)
        cost = footing.cost(near)
        if cost is not None and footing.steps(cell, near):
            yield near, cost * math.hypot(right, ahead)


def _back(came: dict[Cell, Cell], aim: Cell) -> list[Cell]:
    cells = [aim]
    while cells[-1] in came:
        cells.append(came[cells[-1]])
    return cells[::-1]


def _straight(cells: list[Cell], footing: Footing) -> list[Cell]:
    """Only where she has to turn, without the first and the last."""
    turns, at = [], 0
    while at < len(cells) - 1:
        ahead = range(len(cells) - 1, at, -1)
        at = next(
            far
            for far in ahead
            if far == at + 1 or _is_as_good(cells[at : far + 1], footing)
        )
        turns.append(cells[at])
    return turns[:-1]


def _is_as_good(way: list[Cell], footing: Footing) -> bool:
    """Straight on from its first to its last is no worse than the way itself."""
    most = max(footing.cost(cell) or 0.0 for cell in way[1:])
    costs = map(footing.cost, line(way[0], way[-1], 2 * (len(way) - 1)))
    even = all(cost is not None and cost <= most for cost in costs)
    return even and footing.joins(way[0], way[-1])
