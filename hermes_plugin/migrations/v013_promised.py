"""What she means to do for people and gave no moment comes back to her by itself."""

from __future__ import annotations

import sqlite3

from ..spinal_cord.reach import FIRST_IN_APP


def upgrade(connection: sqlite3.Connection) -> None:
    connection.execute(
        "UPDATE intentions SET rings = 1 WHERE kind = 'mean' AND moment = 0 "
        "AND chat_id != 0 AND ABS(chat_id) < ?",
        (FIRST_IN_APP,),
    )
