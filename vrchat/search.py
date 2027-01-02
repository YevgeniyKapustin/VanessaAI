"""To find whom she wants before her: by her eyes, by memory, and only on purpose all round."""

from __future__ import annotations

from vrchat.facing import turn_to
from vrchat.head import Head, Seen

# Nobody in sight: round, step by step.
_STEP_ROUND, _STEPS_ROUND = 60.0, 6
# A voice from further aside than this turns her to it, all the way is so many degrees.
_FROM_ASIDE, _ALL_THE_WAY = 0.2, 90.0
# She does not make them out at every look: so many before they are gone.
_LOOKS = 4


class Search:
    def __init__(self, head: Head) -> None:
        self._head = head

    async def face(self) -> bool:
        """Turns to them; False when they are nowhere round her."""
        return await turn_to(self._head, await self._find())

    async def heed(self, side: float) -> bool:
        """A reflex to a voice: she turns to whom she sees, else to where it is from, and
        no more. To look for them all round is for her to mean."""
        if await self._look() is None and abs(side) > _FROM_ASIDE:
            # It is newer than what she remembers.
            self._head.forget()
            await self._head.turn(side * _ALL_THE_WAY)
        return await turn_to(self._head, await self._about())

    async def _find(self) -> Seen | None:
        person = await self._about()
        if person or self._head.beside:
            return person
        for _ in range(_STEPS_ROUND):
            await self._head.turn(_STEP_ROUND)
            if person := await self._head.look() or await self._peer():
                return person
        return None

    async def _about(self) -> Seen | None:
        head = self._head
        return (
            await self._look()
            or await head.regain()
            or await self._recall()
            or await self._peer()
        )

    async def _look(self) -> Seen | None:
        """Again, while she had them there a moment ago."""
        for _ in range(_LOOKS):
            person = await self._head.look()
            if person or not self._head.sees:
                return person
        return None

    async def _peer(self) -> Seen | None:
        """Somebody stands so close that she sees no name: is it they?"""
        return await self._head.up_close(self._head.unsure)

    async def _recall(self) -> Seen | None:
        """Where she last had them. Not there: then she does not know where they are."""
        head, last = self._head, self._head.seen
        if last is None:
            return None
        await head.turn(last.side)
        person = await head.look() or await head.up_close(head.seen)
        if person is None and not head.beside:
            head.forget()
        return person
