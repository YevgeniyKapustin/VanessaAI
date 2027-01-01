"""A planned task: she picks the moment, a one-time Hermes cron job does the work."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ...broca.visible import visible
from ...prefrontal.schedule import Post

# The job fires on the next cron tick after this.
_SOON = timedelta(minutes=1)

ASK = """You meant to do this task; you thought of it for {when}:
<task>
{text}
</task>
What was wished about time: <wish>{wish}</wish>
When you start it, it runs in the background with your tools and the result
goes to this chat.

The last messages of the chat:
<talk>
{talk}
</talk>

"""
CHOICE = """How things are now:
<situation>
{situation}
</situation>

You decide yourself when it is the right moment, like a person would: in time
for what it is for, not when it is too late to be of use. Answer with exactly
one of:
- start: start it now;
- [later HH:MM]: start it later, local time; you will look again then;
- [silent]: not needed this time (a day off, a holiday, it was done already)."""


def start(post: Post) -> None:
    """Hand the task to Hermes cron as a one-time job delivered to the chat."""
    from cron.jobs import update_job
    from cron.plugin_api import ensure_named_job

    moment = datetime.now(UTC) + _SOON
    job = ensure_named_job(
        f"vanessa-task-{post.id}-{moment:%Y%m%d%H%M}",
        prompt=visible(post.text),
        schedule=moment.isoformat(timespec="seconds"),
        repeat=1,
        deliver=f"telegram:{post.chat_id}",
    )
    # Her words reach the chat as hers, without the cron header and footer.
    update_job(job["id"], {"wrap_response": False})
