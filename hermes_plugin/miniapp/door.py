"""Who may open the screen: Telegram signs the visitor, owners and readers pass.

The page gets from Telegram a line about who opened it. It is signed with the
token of the bot whose button was pressed, so it also says whose diary to show.
The line opens this one route and nothing else of the dashboard.
"""

from __future__ import annotations

import hmac
import json
import time
from hashlib import sha256
from typing import Any
from urllib.parse import parse_qsl

from .bots import Bot, bots

DOOR = "vanessa-telegram"
# Readers have no scope: what was said in private chats is not shown to them.
OWNER = "owner"
_ROUTE = "/api/plugins/vanessa/app"
# The page keeps the line it was opened with; after this it must be reopened.
_FRESH = 24 * 3600


def register_door(ctx: Any) -> None:
    from hermes_cli.dashboard_auth.token_auth import register_token_route

    ctx.register_dashboard_auth_provider(_provider())
    register_token_route(_ROUTE)


def signed_fields(line: str, token: str) -> dict[str, str] | None:
    """What Telegram says in the line; None when this bot did not sign it."""
    fields = dict(parse_qsl(line, keep_blank_values=True))
    given = fields.pop("hash", "")
    said = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    key = hmac.digest(b"WebAppData", token.encode(), sha256)
    expected = hmac.new(key, said.encode(), sha256).hexdigest()
    return fields if hmac.compare_digest(expected.encode(), given.encode()) else None


def visitor(fields: dict[str, str], now: float) -> int | None:
    """The Telegram id of who opened the page, unless that was long ago."""
    try:
        opened = int(fields["auth_date"])
        user = int(json.loads(fields["user"])["id"])
    except (KeyError, TypeError, ValueError):
        return None
    return user if 0 <= now - opened + 60 <= _FRESH else None


def admit(line: str) -> tuple[str, tuple[str, ...]] | None:
    """The home of the bot that signed this line and the scopes of its holder."""
    if "hash=" not in line:
        return None
    for bot in bots():
        fields = signed_fields(line, bot.token)
        if fields is not None:
            return _pass(bot, visitor(fields, time.time()))
    return None


def _pass(bot: Bot, person: int | None) -> tuple[str, tuple[str, ...]] | None:
    if person in bot.owners:
        return str(bot.home), (OWNER,)
    return (str(bot.home), ()) if person in bot.readers else None


class _NoLogin:
    """The provider parts of a real sign-in: this door has none of them."""

    supports_session = False
    interactive_login = False

    def verify_session(self, **_: Any) -> None:
        return None

    def revoke_session(self, **_: Any) -> None:
        return None

    def start_login(self, **_: Any) -> Any:
        raise NotImplementedError("the mini app has no login page")

    complete_login = refresh_session = start_login


def _provider() -> Any:
    from hermes_cli.dashboard_auth import DashboardAuthProvider
    from hermes_cli.dashboard_auth.base import TokenPrincipal

    class TelegramDoor(_NoLogin, DashboardAuthProvider):
        name = DOOR
        display_name = "Telegram mini app"
        supports_token = True

        def verify_token(self, *, token: str) -> TokenPrincipal | None:
            admitted = admit(token)
            if admitted is None:
                return None
            home, scopes = admitted
            return TokenPrincipal(home, DOOR, scopes)

    return TelegramDoor()
