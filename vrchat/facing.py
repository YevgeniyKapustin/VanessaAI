"""To have somebody right before her: she turns to them and looks into their face."""

from __future__ import annotations

from vrchat.head import Head
from vrchat.range import Seen, face

# Within so many degrees aside she looks at them; her eyes alone do not go further.
_FACING, _DRIFTED, _CORRECTIONS = 7.0, 12.0, 3
# So far up or down her head may be off their face, and the highest place of the name that
# is still well in sight.
_OFF, _HIGHEST = 6.0, 20.0


async def turn_to(head: Head, person: Seen | None) -> bool:
    """False when nobody is there."""
    for _ in range(_CORRECTIONS):
        if person is None or not await _correct(head, person, _FACING):
            break
        # Not made out for once: they are where they were a moment ago.
        person = await head.look() or head.before
    return person is not None or head.beside


async def keep(head: Head, person: Seen) -> bool:
    """After somebody who moves; False when there is no need."""
    return await _correct(head, person, _DRIFTED)


async def _correct(head: Head, person: Seen, most: float) -> bool:
    """False when they are right before her."""
    if aside := abs(person.side) > most:
        await head.turn(person.side)
    up = person.above - min(_HIGHEST, face(person.metres))
    if off := abs(up) > _OFF:
        await head.tilt(up)
    return aside or off
