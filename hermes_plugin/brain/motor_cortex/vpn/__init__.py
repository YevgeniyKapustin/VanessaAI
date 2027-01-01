"""The work VPN: up when a tool needs it, down when the work is over."""

from __future__ import annotations

from ....config.settings import settings
from ....db import Database
from .lease import Lease
from .tunnel import Tunnel

__all__ = ["Lease", "Tunnel", "build_lease"]


def build_lease(db: Database) -> Lease | None:
    """None when no VPN profile is set: then nothing here runs at all."""
    if not settings.vpn_profile:
        return None
    tunnel = Tunnel(settings.vpn_profile)
    return Lease(db, tunnel, settings.vpn_for, settings.vpn_idle_minutes)
