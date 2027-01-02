"""Signs named in Russian were lost, «ничего, …» was kept as a thing she waits for.

With the signs back, what she feels for each person is learned anew from the feelings
she still has, without those a slip of her own gave her. Two accounts may be one person.
"""

from __future__ import annotations

import sqlite3

from ..core.side_lines import split_felt, value
from .sql import add_columns

_FELT = """
SELECT user_id, sign, strength, at FROM traces AS felt
WHERE kind = 'felt' AND sign != 0 AND user_id != 0
AND (sign > 0 OR NOT EXISTS (
    SELECT 1 FROM traces AS slip WHERE slip.kind = 'slipped'
    AND slip.chat_id = felt.chat_id AND slip.said = felt.said
)) ORDER BY id
"""


def upgrade(connection: sqlite3.Connection) -> None:
    # 0: this card is not of somebody who has another one.
    add_columns(connection, "people", (("same_as", "INTEGER NOT NULL DEFAULT 0"),))
    _signs(connection)
    _nothings(connection)
    _warmth(connection)


def _signs(connection: sqlite3.Connection) -> None:
    rows = connection.execute("SELECT id, what FROM traces WHERE sign = 0").fetchall()
    for number, text in rows:
        what, _, sign = split_felt(text)
        if what and sign:
            connection.execute(
                "UPDATE traces SET what = ?, sign = ? WHERE id = ?",
                (what, sign, number),
            )


def _nothings(connection: sqlite3.Connection) -> None:
    rows = connection.execute("SELECT id, what FROM intentions").fetchall()
    for number, text in rows:
        if not value(text):
            connection.execute("DELETE FROM intentions WHERE id = ?", (number,))


def _warmth(connection: sqlite3.Connection) -> None:
    """Only where no reaction taught her too: when those came is not known."""
    if connection.execute("SELECT 1 FROM weighed LIMIT 1").fetchone():
        return
    learned: dict[int, tuple[float, int, float]] = {}
    for person, sign, strength, at in connection.execute(_FELT):
        warmth, times, _ = learned.get(person, (0.0, 0, 0.0))
        rate = max(0.1, 0.5 / (times + 1)) * strength / 5 * (1.5 if sign < 0 else 1)
        learned[person] = (warmth + rate * (sign - warmth), times + 1, at)
    connection.execute("UPDATE people SET warmth = 0, warmed = 0, felt = 0")
    connection.executemany(
        "UPDATE people SET warmth = ?, felt = ?, warmed = ? WHERE user_id = ?",
        [(*found, person) for person, found in learned.items()],
    )
