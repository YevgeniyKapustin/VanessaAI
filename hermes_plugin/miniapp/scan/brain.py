"""All the regions of one brain, by the names the map has for them."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import body, feeling, memory, mind, signals
from .base import Region, Scan, region, scanned

logger = logging.getLogger(__name__)

_REGIONS: dict[str, Callable[[Scan], Region]] = {
    "prefrontal": mind.prefrontal,
    "cortex": mind.cortex,
    "motor": mind.motor,
    "broca": mind.broca,
    "temporal": memory.temporal,
    "occipital": memory.occipital,
    "cingulate": feeling.cingulate,
    "basal": feeling.basal,
    "thalamus": body.thalamus,
    "hypothalamus": body.hypothalamus,
    "reward": feeling.reward,
    "amygdala": feeling.amygdala,
    "hippocampus": memory.hippocampus,
    "cerebellum": memory.cerebellum,
    "stem": body.stem,
    "spinal": body.spinal,
}


def brain(home: Path) -> dict[str, Any]:
    with scanned(home) as scan:
        return {
            "now": scan.now,
            "state": _told(body.state, scan) or {},
            "regions": {
                name: _told(tell, scan) or region() for name, tell in _REGIONS.items()
            },
            "signals": _told(signals.signals, scan) or [],
        }


def _told(tell: Callable[[Scan], Any], scan: Scan) -> Any:
    """A database of another version may miss something: the rest is still shown."""
    try:
        return tell(scan)
    except sqlite3.Error as error:
        logger.warning("no scan of %s: %s", tell.__name__, error)
        return None
