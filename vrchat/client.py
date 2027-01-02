"""Opens her client of VRChat with settings of its own.

All clients on a computer share one set of settings, whatever their profile, and each
reads it once, as it starts. So hers lie there only while she starts, then yours come
back: otherwise you would speak into her cable.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import time
from pathlib import Path

from vrchat import game, osc
from vrchat.room import LOGS, PROFILE, born, is_hers
from vrchat.settings import Settings, Value, number, text, whole

logger = logging.getLogger(__name__)

_GAME = Path(os.environ["PROGRAMFILES(X86)"], "Steam/steamapps/common/VRChat")
_ARRIVED = "[Behaviour] Entering Room"
_OPTIONS = (
    "--no-steam",
    "--no-vr",
    PROFILE,
    f"--osc={osc.PORT}:127.0.0.1:{osc.PORT + 1}",
    "--fps=30",
    "--skip-registry-install",
    *("-screen-fullscreen", "0", "-screen-width", "960", "-screen-height", "540"),
)
_HERS = {
    "VRC_INPUT_MIC_DEVICE_NAME_Desktop": text("CABLE Output (VB-Audio Virtual Cable)"),
    # Always open, and on in every world she comes to.
    "VRC_INPUT_MIC_MODE": whole(1),
    "VRC_INPUT_MIC_ON_JOIN": whole(1),
    "VRC_INPUT_MIC_ENABLED": whole(1),
    "VRC_INPUT_OSC": whole(1),
    "UI.Settings.Osc": whole(1),
    # A portal takes nobody who only walks into it: behind it are strangers.
    "VRC_ASK_TO_PORTAL": whole(1),
    # The hints of the game and her own portrait in the corner are not in the world.
    "VRC_DESKTOP_HUD_HIDDEN": whole(1),
    "VRC_DESKTOP_HUD_SHOW_CONTEXTUAL_CONTROLS": whole(0),
    "VRC_INPUT_SHOW_TOOLTIPS": whole(0),
    "PersonalMirror.ShowFaceMirrorDesktop": whole(0),
    # Or she hears nobody farther than a step away.
    "VRC_EARMUFF_MODE": whole(0),
    # Voices alone, and softly: she hears them all the same.
    "AUDIO_MASTER_STEAMAUDIO": number(0.1),
    "AUDIO_GAME_VOICE_STEAMAUDIO": number(0.55),
    "AUDIO_GAME_SFX_STEAMAUDIO": number(0.0),
    "AUDIO_GAME_AVATARS_STEAMAUDIO": number(0.0),
    "AUDIO_GAME_PROPS_STEAMAUDIO": number(0.0),
    "AUDIO_UI_ENABLED": whole(0),
}
# Yours, while hers lie in their place: a start broken off must not lose them.
_KEPT = Path(__file__).with_name("yours.json")
# The game reads the last of them as she comes to a world; she may have to sign in first.
_LONGEST, _SETTLED, _STEP = 300.0, 20.0, 2.0


def start() -> None:
    settings = Settings()
    _bring_back(settings)
    if game.process() is not None:
        logger.info("her client is open already")
        return
    _lay_hers(settings)
    try:
        started = time.time()
        subprocess.Popen([_GAME / "launch.exe", *_OPTIONS], cwd=_GAME)  # noqa: S603
        logger.info("her client starts; do not open yours yet")
        _wait(started)
    finally:
        _bring_back(settings)
    logger.info("your settings are back, you may open yours")


def _wait(started: float) -> None:
    while not _has_come(started) and time.time() < started + _LONGEST:
        time.sleep(_STEP)
    time.sleep(_SETTLED)


def _has_come(started: float) -> bool:
    """She stands in a world: the game writes it to the log of that start."""
    fresh = (log for log in LOGS.glob("output_log_*.txt") if born(log) > started)
    return any(
        _ARRIVED in log.read_text(encoding="utf-8", errors="replace")
        for log in fresh
        if is_hers(log)
    )


def _lay_hers(settings: Settings) -> None:
    yours = {name: settings.get(name) for name in _HERS}
    told = {name: value and (value[0], value[1].hex()) for name, value in yours.items()}
    _KEPT.write_text(json.dumps(told), encoding="utf-8")
    for name, value in _HERS.items():
        settings.put(name, value)


def _bring_back(settings: Settings) -> None:
    """Only what is still hers: you may have changed something meanwhile."""
    if not _KEPT.exists():
        return
    for name, told in json.loads(_KEPT.read_text(encoding="utf-8")).items():
        yours: Value | None = told and (told[0], bytes.fromhex(told[1]))
        if settings.get(name) == _HERS.get(name):
            settings.put(name, yours)
    _KEPT.unlink()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    start()
