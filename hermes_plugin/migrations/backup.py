"""The database as it was before the steps: putting it back is the way to roll back."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path


def keep_copy(connection: sqlite3.Connection, version: int) -> None:
    """``data.db.v<version>`` beside the database, the only one of its kind.

    Called under the write lock before anything is written, so a second
    connection reads the database whole. Nothing for an empty or in-memory one.
    """
    path = next(
        row[2] for row in connection.execute("PRAGMA database_list") if row[1] == "main"
    )
    if not path or not connection.execute("SELECT 1 FROM sqlite_master").fetchone():
        return
    source = Path(path)
    prefix = f"{source.name}.v"
    copy = source.with_name(f"{prefix}{version}")
    copy.unlink(missing_ok=True)
    with (
        closing(sqlite3.connect(source)) as reader,
        closing(sqlite3.connect(copy)) as writer,
    ):
        reader.backup(writer)
    for old in source.parent.iterdir():
        number = old.name.removeprefix(prefix)
        if old != copy and old.name.startswith(prefix) and number.isdigit():
            old.unlink()
