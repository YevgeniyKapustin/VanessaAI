"""What she means to do: her plans, posts, wakings and Hermes jobs."""

from __future__ import annotations

import json
from typing import Any

from .sources import data_rows, home

_MARKS = ("free_time_next", "free_time_started", "sleep_night")
_PROMPT = 240


def plans() -> dict[str, Any]:
    return {
        "plans": data_rows("SELECT at, about FROM plans ORDER BY at"),
        "posts": data_rows(
            "SELECT text, wish, cron, task, next_run FROM posts "
            "WHERE done_at IS NULL ORDER BY next_run"
        ),
        "initiatives": data_rows(
            "SELECT kind, sent_at, landed FROM initiatives ORDER BY id DESC LIMIT 30"
        ),
        "unsaid": data_rows(
            "SELECT text, created_at FROM unsaid ORDER BY id DESC LIMIT 30"
        ),
        "marks": _marks(),
        "jobs": _jobs(),
    }


def _marks() -> dict[str, int]:
    marks = ", ".join("?" for _ in _MARKS)
    rows = data_rows(
        f"SELECT name, value FROM marks WHERE name IN ({marks})",  # noqa: S608 - constants only
        *_MARKS,
    )
    return {row["name"]: row["value"] for row in rows}


def _jobs() -> list[dict[str, Any]]:
    """Hermes cron jobs still waiting to run."""
    path = home() / "cron" / "jobs.json"
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    jobs = stored.get("jobs", []) if isinstance(stored, dict) else stored
    return [_job(job) for job in jobs if job.get("enabled")]


def _job(job: dict[str, Any]) -> dict[str, Any]:
    schedule = job.get("schedule") or {}
    prompt = str(job.get("prompt") or "")
    return {
        "name": job.get("name") or job.get("id"),
        "next": job.get("next_run_at"),
        "schedule": schedule.get("display") or schedule.get("kind") or "",
        "prompt": prompt[:_PROMPT],
    }
