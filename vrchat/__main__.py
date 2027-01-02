"""python -m vrchat <host as SSH knows it> [--port N]"""

from __future__ import annotations

import argparse
import asyncio
import logging
from contextlib import suppress
from pathlib import Path

from vrchat.body import run

# The `vrchat_port` setting of the plugin on the host.
_PORT = 8790
# What the window shows, of the last start.
_LOG = Path(__file__).with_name("body.log")


def main() -> None:
    asked = argparse.ArgumentParser(description="Her body in VRChat.")
    asked.add_argument("host", nargs="?", default="", help="empty: this machine")
    asked.add_argument("--port", type=int, default=_PORT)
    told = asked.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=(
            logging.StreamHandler(),
            logging.FileHandler(_LOG, mode="w", encoding="utf-8"),
        ),
    )
    with suppress(KeyboardInterrupt):
        asyncio.run(run(told.host, told.port))


main()
