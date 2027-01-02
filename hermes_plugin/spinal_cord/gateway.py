"""What a nerve asks the gateway: who carries this talk, and whether she is at work in it."""

from __future__ import annotations

from typing import Any


def adapter_for(gateway: Any, source: Any) -> Any:
    """The bot or the body this chat talks to: ``gateway.adapters`` holds only the
    main profile's."""
    return gateway._adapter_for_source(source)


def way_to(adapter: Any, chat_id: int) -> dict[str, Any] | None:
    """How Hermes names the last talk of this bot there; it keeps that over a restart."""
    from gateway.run import _gateway_runner_ref

    gateway = _gateway_runner_ref()
    talks = gateway.session_store.list_sessions() if gateway else []
    there = [x.origin for x in talks if x.origin and x.origin.chat_id == str(chat_id)]
    # The store is one for all profiles; the newest talk comes first.
    ours = (source for source in there if adapter_for(gateway, source) is adapter)
    source = next(ours, None)
    return source.to_dict() if source else None


def running_key(gateway: Any, source: Any) -> str | None:
    """The session key of this chat while an agent runs in it.

    The key, not the session id: a long turn may compress its history, and
    Hermes gives it a new session id then.
    """
    from gateway.run import _AGENT_PENDING_SENTINEL

    key_for = getattr(gateway, "_session_key_for_source", None)
    key = key_for(source) if key_for else None
    agent = (getattr(gateway, "_running_agents", None) or {}).get(key)
    if agent is None or agent is _AGENT_PENDING_SENTINEL:
        return None
    return key
