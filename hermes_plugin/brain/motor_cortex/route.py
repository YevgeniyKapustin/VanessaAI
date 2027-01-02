"""The way to a spot on her map, round what has held her before.

Where she has walked already she walks again sooner than where she has never been.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Iterable, Iterator

from ..cortex.bearings import Spot

type _Cell = tuple[int, int]
type _Costs = Callable[[_Cell], float | None]

# The side of a cell in metres, and how far round the straight way she thinks.
_SIDE, _ROUND = 0.5, 8
# Nothing goes so near by what held her; so near before the aim it is the aim itself.
_HOLDS, _AIM = 0.6, 1.6
# A metre where she has not walked yet is as long as so many: something may hold her.
_UNKNOWN = 2.5
_STEPS = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]


def route(
    here: Spot, there: Spot, trod: Iterable[Spot], walls: Iterable[Spot]
) -> list[Spot]:
    """The spots where she turns, the last one is ``there``."""
    walls = [wall for wall in walls if math.dist(wall, there) > _AIM]
    if not any(_off(wall, here, there) < _HOLDS for wall in walls):
        return [there]
    start, aim = _cell(here), _cell(there)
    costs = _costs(start, aim, {_cell(spot) for spot in trod}, walls)
    cells = _search(start, aim, costs)
    return [*map(_spot, _straight(cells, costs)), there]


def _costs(start: _Cell, aim: _Cell, trod: set[_Cell], walls: list[Spot]) -> _Costs:
    """What a step into a cell costs; None: no way there."""
    low = [min(pair) - _ROUND for pair in zip(start, aim, strict=True)]
    high = [max(pair) + _ROUND for pair in zip(start, aim, strict=True)]

    def cost(cell: _Cell) -> float | None:
        if cell in trod or cell in (start, aim):
            return 1.0
        inside = low[0] <= cell[0] <= high[0] and low[1] <= cell[1] <= high[1]
        if not inside or any(math.dist(_spot(cell), w) < _HOLDS for w in walls):
            return None
        return _UNKNOWN

    return cost


def _search(start: _Cell, aim: _Cell, costs: _Costs) -> list[_Cell]:
    """Empty when there is no way round."""
    came: dict[_Cell, _Cell] = {}
    best, edge = {start: 0.0}, [(0.0, start)]
    while edge and edge[0][1] != aim:
        _, cell = heapq.heappop(edge)
        for near, cost in _next(cell, costs):
            gone = best[cell] + cost
            if gone < best.get(near, math.inf):
                best[near], came[near] = gone, cell
                heapq.heappush(edge, (gone + math.dist(near, aim), near))
    return _back(came, aim) if edge else []


def _next(cell: _Cell, costs: _Costs) -> Iterator[tuple[_Cell, float]]:
    for right, ahead in _STEPS:
        near = (cell[0] + right, cell[1] + ahead)
        cost = costs(near)
        if cost is not None:
            yield near, cost * math.hypot(right, ahead)


def _back(came: dict[_Cell, _Cell], aim: _Cell) -> list[_Cell]:
    cells = [aim]
    while cells[-1] in came:
        cells.append(came[cells[-1]])
    return cells[::-1]


def _straight(cells: list[_Cell], costs: _Costs) -> list[_Cell]:
    """Only where she has to turn, without the first and the last."""
    turns, at = [], 0
    while at < len(cells) - 1:
        ahead = range(len(cells) - 1, at, -1)
        at = next(
            far for far in ahead if far == at + 1 or _is_as_good(cells, at, far, costs)
        )
        turns.append(cells[at])
    return turns[:-1]


def _is_as_good(cells: list[_Cell], at: int, far: int, costs: _Costs) -> bool:
    """Straight on from one to the other is no worse than the way found between them."""
    found = [costs(cell) or 0.0 for cell in cells[at + 1 : far + 1]]
    steps = 2 * (far - at)
    line = (
        costs(
            (
                round(cells[at][0] + (cells[far][0] - cells[at][0]) * step / steps),
                round(cells[at][1] + (cells[far][1] - cells[at][1]) * step / steps),
            )
        )
        for step in range(1, steps + 1)
    )
    return all(cost is not None and cost <= max(found) for cost in line)


def _off(wall: Spot, here: Spot, there: Spot) -> float:
    """How far from the straight way it is."""
    right, ahead = there[0] - here[0], there[1] - here[1]
    length = right**2 + ahead**2 or 1.0
    along = ((wall[0] - here[0]) * right + (wall[1] - here[1]) * ahead) / length
    along = max(0.0, min(1.0, along))
    return math.dist(wall, (here[0] + along * right, here[1] + along * ahead))


def _cell(spot: Spot) -> _Cell:
    return round(spot[0] / _SIDE), round(spot[1] / _SIDE)


def _spot(cell: _Cell) -> Spot:
    return cell[0] * _SIDE, cell[1] * _SIDE
