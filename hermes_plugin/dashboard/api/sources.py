"""Where the dashboard reads from. Everything is opened read-only."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from hermes_constants import get_hermes_home

_PLUGIN = "vanessa"


def home() -> Path:
    return Path(get_hermes_home())


@contextmanager
def at_home(path: str) -> Iterator[None]:
    """Read another profile's files; only this request sees the change."""
    from hermes_constants import reset_hermes_home_override, set_hermes_home_override

    token = set_hermes_home_override(path)
    try:
        yield
    finally:
        reset_hermes_home_override(token)


def data_dir() -> Path:
    from plugins.plugin_storage import plugin_data_dir

    return Path(plugin_data_dir(_PLUGIN))


def plugin_dir() -> Path:
    """The installed plugin: this file sits in ``<plugin>/dashboard/api``."""
    return Path(__file__).resolve().parents[2]


@contextmanager
def _open(path: Path) -> Iterator[sqlite3.Connection | None]:
    if not path.exists():
        yield None
        return
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
    finally:
        connection.close()


def state_rows(sql: str, *params: Any) -> list[dict[str, Any]]:
    """Rows from the Hermes session store: turns, reasoning, tokens."""
    return _rows(home() / "state.db", sql, params)


def data_rows(sql: str, *params: Any) -> list[dict[str, Any]]:
    """Rows from the plugin's own database: journal, notes, plans."""
    return _rows(data_dir() / "data.db", sql, params)


def rows_of(path: Path, sql: str, *params: Any) -> list[dict[str, Any]]:
    """Rows from another SQLite file of Hermes, such as the fact store."""
    return _rows(path, sql, params)


def _rows(path: Path, sql: str, params: tuple) -> list[dict[str, Any]]:
    with _open(path) as connection:
        if connection is None:
            return []
        try:
            return [dict(row) for row in connection.execute(sql, params)]
        except sqlite3.OperationalError:
            return []  # a column or table this version does not have yet


def text_lines(path: Path, last: int) -> list[str]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", errors="replace") as handle:
        return [line.rstrip("\n") for line in handle][-last:]
