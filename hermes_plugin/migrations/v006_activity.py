"""Her rhythm and the stream of her thoughts take the place of free time.

What she had planned ahead becomes what she means to do for herself (chat 0), with
the same moment.
"""

from __future__ import annotations

import sqlite3
import time

from .sql import run

_SCHEMA = """
CREATE TABLE IF NOT EXISTS rhythm (
    id INTEGER PRIMARY KEY, at REAL NOT NULL, pressure REAL NOT NULL,
    asleep REAL NOT NULL, woke REAL NOT NULL, peak REAL NOT NULL,
    peak_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS thoughts (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, what TEXT NOT NULL,
    pull TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS thoughts_at ON thoughts (at);
DELETE FROM marks WHERE name LIKE 'free\\_time\\_%' ESCAPE '\\';
UPDATE initiatives SET kind = 'own' WHERE kind = 'free_time'
"""
_MOVE = """
INSERT INTO intentions (chat_id, kind, what, since, at, moment, rings)
SELECT 0, 'mean', about, :now, :now, at, 1 FROM plans WHERE at > :now ORDER BY at
"""


def upgrade(connection: sqlite3.Connection) -> None:
    run(connection, _SCHEMA)
    connection.execute(_MOVE, {"now": time.time()})
    connection.execute("DROP TABLE plans")
