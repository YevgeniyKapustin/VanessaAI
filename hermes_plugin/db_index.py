"""The word index of the journal, by which old talk is found."""

from __future__ import annotations

import logging
import sqlite3

logger = logging.getLogger(__name__)


def _folded(column: str) -> str:
    """The tokenizer takes «ё» and «е» for two letters."""
    return f"replace(replace({column}, 'ё', 'е'), 'Ё', 'Е')"


_ADD = (
    "INSERT INTO messages_fts (rowid, text) "  # noqa: S608 - constants only
    f"VALUES (new.id, {_folded('new.text')});"
)
_DROP = (
    "INSERT INTO messages_fts (messages_fts, rowid, text) "  # noqa: S608 - constants only
    f"VALUES ('delete', old.id, {_folded('old.text')});"
)
_INDEX = f"""
BEGIN;
CREATE VIEW IF NOT EXISTS messages_folded AS
    SELECT id, {_folded("text")} AS text FROM messages;
CREATE VIRTUAL TABLE messages_fts
    USING fts5 (text, content='messages_folded', content_rowid='id');
CREATE TRIGGER messages_fts_add AFTER INSERT ON messages BEGIN {_ADD} END;
CREATE TRIGGER messages_fts_drop AFTER DELETE ON messages BEGIN {_DROP} END;
CREATE TRIGGER messages_fts_edit AFTER UPDATE OF text ON messages
    BEGIN {_DROP} {_ADD} END;
INSERT INTO messages_fts (messages_fts) VALUES ('rebuild');
COMMIT;
"""  # noqa: S608 - constants only


def index_talk(connection: sqlite3.Connection) -> bool:
    """Built once, also for the talk heard before. False without FTS5."""
    found = "SELECT 1 FROM sqlite_master WHERE name = 'messages_fts'"
    if connection.execute(found).fetchone():
        return True
    try:
        connection.executescript(_INDEX)
    except sqlite3.OperationalError:
        connection.rollback()
        logger.warning("old talk is not searched: no word index", exc_info=True)
        return False
    return True
