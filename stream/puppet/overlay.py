"""One script for the page out of the parts of the avatar."""

import base64
import json
from pathlib import Path

HERE = Path(__file__).parent
PARTS = ("voice", "scene", "hand", "poses", "arms", "gestures", "motion", "main")


def overlay():
    boxes, arms, sleeve = (json.loads((HERE / "art" / f"{n}.json").read_text(encoding="utf-8")) for n in ("boxes", "arms", "sleeve"))
    art = {n: "data:image/png;base64," + base64.b64encode((HERE / "art" / f"{n}.png").read_bytes()).decode() for n in (*boxes, *arms, "sleeve")}
    code = "\n".join((HERE / f"{p}.js").read_text(encoding="utf-8") for p in PARTS)
    return (f"(() => {{\nif (window.top !== window || window.vanessa) return;\nconst ART = {json.dumps(art)}, BOXES = {json.dumps(boxes)}, ARMS = {json.dumps(arms)}, SLEEVE = {json.dumps(sleeve)};\n"
            f"{code}\n}})();")
