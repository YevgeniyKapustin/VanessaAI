"""How things stand as her turn ends, for her look back."""

from __future__ import annotations

from dataclasses import dataclass

from ..thalamus.turns import Turn
from .work import Job


def still_running(session_id: str) -> str:
    """Her helpers and background commands whose end starts her turn by itself."""
    from hermes_cli.goals import count_active_delegations, gather_background_processes

    helpers = count_active_delegations(session_id)
    names = [f"helpers: {helpers}"] if helpers else []
    commands = [
        process["command"]
        for process in gather_background_processes(owner_task_id=session_id)
        if process.get("notify_on_complete")
    ]
    return "\n".join(names + commands) or "nothing"


@dataclass(slots=True)
class End:
    turn: Turn
    job: Job
    answer: str
    alone: int
    running: str

    def shown(self) -> str:
        steps = "\n".join(self.job.steps) or "none"
        return (
            f"<your_steps>\n{steps}\n</your_steps>\n"
            f"<still_running>\n{self.running}\n</still_running>\n"
            f"<turns_alone>{self.alone}</turns_alone>\n"
            f"<your_answer>\n{self.answer}\n</your_answer>"
        )
