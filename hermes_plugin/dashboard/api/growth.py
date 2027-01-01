"""How she changes: her commits, deploys and what she learns about people."""

from __future__ import annotations

import re
import subprocess
from typing import Any

from .sources import data_dir, data_rows, home, text_lines

_DEPLOY = re.compile(r"^(\S+ \S+) (installed|confirmed|rolled back)\s*(.*)$")
_FIELDS = "%h%x1f%an%x1f%at%x1f%s"
# Every path it has had in git, the current one first.
_PERSONA = (
    "hermes_plugin/brain/prefrontal/persona.md",
    "hermes_plugin/prefrontal/persona.md",
    "hermes_plugin/prompt/persona.md",
)
_NOTE = 400


def growth() -> dict[str, Any]:
    return {
        "deploys": _deploys(),
        "commits": _commits(),
        "persona": _commits(*_PERSONA),
        "notes": [_short(row) for row in _notes()],
        "kinds": data_rows("SELECT kind, COUNT(*) AS count FROM notes GROUP BY kind"),
        "people": data_rows("SELECT COUNT(*) AS count FROM people"),
    }


def _deploys() -> list[dict[str, str]]:
    lines = text_lines(home() / "logs" / "self_deploy.log", 200)
    found = (_DEPLOY.match(line) for line in reversed(lines))
    return [
        {"at": match[1], "what": match[2], "detail": match[3]}
        for match in found
        if match
    ]


def _commits(*paths: str) -> list[dict[str, Any]]:
    command = ["git", "log", "-n", "40", f"--format={_FIELDS}"]
    try:
        out = subprocess.run(  # noqa: S603 - fixed arguments
            [*command, "--", *paths] if paths else command,
            cwd=data_dir() / "repo",
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [_commit(line.split("\x1f")) for line in out.splitlines() if line]


def _commit(fields: list[str]) -> dict[str, Any]:
    sha, author, at, subject = fields
    return {"sha": sha, "author": author, "at": int(at), "subject": subject}


def _notes() -> list[dict[str, Any]]:
    return data_rows(
        "SELECT n.kind, n.title, n.body, n.created_at, p.name AS about "
        "FROM notes n LEFT JOIN people p ON p.user_id = n.user_id "
        "ORDER BY n.id DESC LIMIT 40"
    )


def _short(row: dict[str, Any]) -> dict[str, Any]:
    body = row["body"] or ""
    return row | {"body": body if len(body) <= _NOTE else body[:_NOTE] + " …"}
