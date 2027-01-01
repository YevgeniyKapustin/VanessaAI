"""Hermes' own questions with options, which an app needs and a bot does not."""

from __future__ import annotations

import logging
import sys

from hermes_cli.config import read_raw_config

from ...brain.brainstem.bootstrap import lookup, write
from ...db import Database
from ..telegram.setup import FORMS, QUIET

logger = logging.getLogger(__name__)

_FORMS_BACK = "forms_given_back"


def give_back_forms(db: Database) -> None:
    """Version 0.1.0 switched them off without a bot too, in an app that needs them.

    Done once: whoever switches them off later means it.
    """
    if "gateway.run" not in sys.modules or db.mark(_FORMS_BACK) is not None:
        return
    db.set_mark(_FORMS_BACK, 1)
    if lookup(read_raw_config(), FORMS) == QUIET[FORMS]:
        write(FORMS, [])
        logger.info("Hermes' own questions with options are back")
