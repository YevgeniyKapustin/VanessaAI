"""Two accounts of one person: she knows it, as one knows a friend by another phone.

What she feels is then for the person, not for the account. Cards, notes and rights stay
with each account as they are.
"""

from __future__ import annotations

from ....db import Database

_PERSON = "CASE same_as WHEN 0 THEN user_id ELSE same_as END"


def person_of(db: Database, user_id: int) -> int:
    """The account that stands for the person; an unknown one for itself."""
    rows = db.rows(f"SELECT {_PERSON} FROM people WHERE user_id = ?", user_id)  # noqa: S608 - constants only
    return rows[0][0] if rows else user_id


def accounts(db: Database, user_id: int) -> tuple[int, ...]:
    """All the accounts of whoever has this one."""
    person = person_of(db, user_id)
    rows = db.rows(
        "SELECT user_id FROM people WHERE same_as = ? AND user_id != ?", person, person
    )
    return person, *(row[0] for row in rows)


def join(db: Database, one: int, other: int) -> None:
    """They are one person. What she feels is taken together, by how often she felt."""
    person, second = person_of(db, one), person_of(db, other)
    if person == second:
        return
    ((warm, at, times), (warm2, at2, times2)) = (
        db.rows("SELECT warmth, warmed, felt FROM people WHERE user_id = ?", each)[0]
        for each in (person, second)
    )
    both = times + times2
    warmth = (warm * times + warm2 * times2) / both if both else 0.0
    db.write(
        "UPDATE people SET same_as = ? WHERE user_id = ? OR same_as = ?",
        person,
        second,
        second,
    )
    db.write(
        "UPDATE people SET warmth = ?, warmed = ?, felt = ? "
        "WHERE user_id = ? OR same_as = ?",
        warmth,
        max(at, at2),
        both,
        person,
        person,
    )
