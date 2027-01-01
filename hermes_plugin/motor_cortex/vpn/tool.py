"""``vanessa_vpn``: the work VPN by hand, when it must stay up longer."""

from __future__ import annotations

from typing import Any

from .lease import Lease


def on_vpn(lease: Lease | None, args: dict[str, Any]) -> Any:
    if lease is None:
        raise ValueError("no VPN is set up")
    action = args.get("action")
    if action == "on":
        problem = lease.switch_on(int(args.get("minutes") or 0))
        return {"error": problem} if problem else lease.status()
    if action == "off":
        return {"off": lease.switch_off()}
    return lease.status()
