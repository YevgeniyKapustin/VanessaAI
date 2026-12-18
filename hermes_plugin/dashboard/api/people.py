"""What she thinks of the people she knows: her portrait of each and her notes."""

from __future__ import annotations

from typing import Any

from .sources import data_rows

_PERSONAL = ("moment", "fact", "quote")


def people() -> list[dict[str, Any]]:
    """Everybody she has a portrait or a note about, the most remembered first."""
    notes: dict[int, list[dict[str, Any]]] = {}
    for row in data_rows(
        "SELECT id, user_id, kind, body, created_at FROM notes "
        "WHERE user_id IS NOT NULL AND kind IN (?, ?, ?) ORDER BY id DESC",
        *_PERSONAL,
    ):
        notes.setdefault(row.pop("user_id"), []).append(row)
    found = [
        {
            "id": row["user_id"],
            "name": row["name"],
            "aliases": [item for item in (row["aliases"] or "").split("|") if item],
            "portrait": row["portrait"] or "",
            "notes": notes.get(row["user_id"], []),
        }
        for row in data_rows("SELECT user_id, name, aliases, portrait FROM people")
    ]
    known = [item for item in found if item["portrait"] or item["notes"]]
    return sorted(known, key=lambda item: (-len(item["notes"]), item["name"]))
