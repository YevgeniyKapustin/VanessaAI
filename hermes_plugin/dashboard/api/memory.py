"""Her memory in layers: what is always in mind, facts, the notebook."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .people import people
from .sources import home, rows_of

_VAULT_KEY = "OBSIDIAN_VAULT_PATH"
_LINK = re.compile(r"\[\[([^\]|#]+)")
_FACTS = 60


def memory() -> dict[str, Any]:
    vault = _vault()
    return {
        "mind": read_text(home() / "memories" / "MEMORY.md"),
        "user": read_text(home() / "memories" / "USER.md"),
        "notes": _notes(vault) if vault else [],
        "facts": rows_of(
            home() / "memory_store.db",
            "SELECT fact_id AS id, content, category, updated_at FROM facts"
            " ORDER BY updated_at DESC LIMIT ?",
            _FACTS,
        ),
        "fact_count": _fact_count(),
        "people": people(),
        "limits": _limits(),
    }


def note(name: str) -> dict[str, Any] | None:
    vault = _vault()
    path = _inside(vault, name) if vault else None
    if path is None or not path.is_file():
        return None
    back = [
        item["name"]
        for item in _notes(vault)
        if item["name"] != name and name in _links(vault / f"{item['name']}.md")
    ]
    return {"name": name, "text": read_text(path), "backlinks": back}


def _vault() -> Path | None:
    value = os.environ.get(_VAULT_KEY) or _from_env_file()
    path = Path(value).expanduser() if value else None
    return path if path and path.is_dir() else None


def _from_env_file() -> str:
    """The dashboard may run without the gateway's environment."""
    for line in read_text(home() / ".env").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == _VAULT_KEY:
            return value.strip().strip("\"'")
    return ""


def notebook_files() -> list[tuple[str, Path]]:
    """Every note of the notebook by its name, hidden folders left out."""
    vault = _vault()
    return [(_name(vault, path), path) for path in _paths(vault)] if vault else []


def _paths(vault: Path) -> list[Path]:
    return [
        path
        for path in vault.rglob("*.md")
        if not any(part.startswith(".") for part in path.relative_to(vault).parts)
    ]


def _name(vault: Path, path: Path) -> str:
    return path.relative_to(vault).with_suffix("").as_posix()


def _notes(vault: Path) -> list[dict[str, Any]]:
    found = [
        {
            "name": _name(vault, path),
            "at": int(path.stat().st_mtime),
            "size": path.stat().st_size,
        }
        for path in _paths(vault)
    ]
    return sorted(found, key=lambda item: item["name"].lower())


def _inside(vault: Path, name: str) -> Path | None:
    path = (vault / f"{name}.md").resolve()
    return path if path.is_relative_to(vault.resolve()) else None


def _links(path: Path) -> set[str]:
    return {match.strip() for match in _LINK.findall(read_text(path))}


def _limits() -> dict[str, int]:
    """How much fits in her head: the Hermes memory settings or their defaults."""
    from hermes_cli.config import read_raw_config

    settings = read_raw_config().get("memory") or {}
    return {
        "mind": int(settings.get("memory_char_limit") or 2200),
        "user": int(settings.get("user_char_limit") or 1375),
    }


def _fact_count() -> int:
    found = rows_of(home() / "memory_store.db", "SELECT COUNT(*) AS n FROM facts")
    return int(found[0]["n"]) if found else 0


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
