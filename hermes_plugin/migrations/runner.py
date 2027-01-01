"""Runs the steps a database has not had yet, each once.

The version of a database is ``PRAGMA user_version``; a step is a module
``v<number>_<what>.py`` beside this one with a function ``upgrade(connection)``.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
import re
import sqlite3
from collections.abc import Callable
from pathlib import Path

from .backup import keep_copy

logger = logging.getLogger(__name__)

Step = Callable[[sqlite3.Connection], None]

_NAME = re.compile(r"v(\d+)_\w+")
# Another process may be in the middle of the same steps.
_WAIT_MS = 60_000


def _steps() -> list[Step]:
    """In the order of their numbers, which run from 1 with no gap and no double."""
    found = sorted(
        (int(match[1]), module.name)
        for module in pkgutil.iter_modules([str(Path(__file__).parent)])
        if (match := _NAME.fullmatch(module.name))
    )
    if [number for number, _ in found] != list(range(1, len(found) + 1)):
        raise RuntimeError(f"migrations have a gap or a double number: {found}")
    return [
        importlib.import_module(f"{__package__}.{name}").upgrade for _, name in found
    ]


def _version(connection: sqlite3.Connection) -> int:
    return connection.execute("PRAGMA user_version").fetchone()[0]


def _take(connection: sqlite3.Connection, number: int, step: Step) -> None:
    """The step and its number together, or neither."""
    connection.execute("SAVEPOINT step")
    try:
        step(connection)
        connection.execute(f"PRAGMA user_version = {number}")
    except BaseException:
        # Some errors of SQLite have rolled everything back by themselves.
        if connection.in_transaction:
            connection.execute("ROLLBACK TO step")
        raise
    connection.execute("RELEASE step")


def _climb(connection: sqlite3.Connection, steps: list[Step]) -> None:
    """One lock over all the steps: nobody else starts between two of them.

    So the copy stays the one from before the first step. Steps done before
    a failed one are kept.
    """
    connection.execute("BEGIN IMMEDIATE")
    try:
        found = _version(connection)
        if found >= len(steps):
            return
        keep_copy(connection, found)
        for number, step in enumerate(steps[found:], found + 1):
            _take(connection, number, step)
        logger.info("data.db: from version %d to %d", found, len(steps))
    finally:
        connection.commit()


def migrate(connection: sqlite3.Connection) -> None:
    steps = _steps()
    found = _version(connection)
    if found > len(steps):
        logger.warning(
            "data.db is of version %d, this plugin knows %d: left as it is",
            found,
            len(steps),
        )
    if found >= len(steps):
        return
    usual = connection.execute("PRAGMA busy_timeout").fetchone()[0]
    connection.execute(f"PRAGMA busy_timeout = {_WAIT_MS}")
    try:
        _climb(connection, steps)
    finally:
        connection.execute(f"PRAGMA busy_timeout = {int(usual)}")
