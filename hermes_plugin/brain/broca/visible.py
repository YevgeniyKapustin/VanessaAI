"""The text of her cron jobs without characters nobody can see."""

from __future__ import annotations


def visible(prompt: str) -> str:
    """Hermes refuses a whole job over one invisible character in its prompt.

    People paste them into chats without knowing, and her jobs quote the chats.
    """
    # What Hermes itself does with a job that has skills: the same list, and the
    # joiners inside an emoji stay.
    from cron.prompt_scan import _strip_invisible_unicode

    return _strip_invisible_unicode(prompt)[0]
