"""Cut every layer of the drawing to its own box, so the page loads no empty pixels.

Run with a Python that has Pillow after concept-art/vtuber/mend_layers.py.
Coordinates are those of the drawing, 1024x1536; pictures are kept at 3/4 of it, as they are shown.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

HERE = Path(__file__).parent
ART = HERE.parent.parent / "concept-art" / "vtuber"
SCALE = 0.75


def pack(name, picture, boxes):
    left, top, right, bottom = picture.getchannel("A").point(lambda a: 255 if a > 2 else 0).getbbox()
    box = (max(0, left - 4) // 4 * 4, max(0, top - 4) // 4 * 4, min(1024, (right + 7) // 4 * 4), min(1536, (bottom + 7) // 4 * 4))
    part = picture.crop(box)
    part.resize((round(part.width * SCALE), round(part.height * SCALE)), Image.LANCZOS).save(HERE / "art" / f"{name}.png")
    boxes[name] = [box[0], box[1], box[2] - box[0], box[3] - box[1]]


def dark(a):
    """Hair and brows without the crumbs of skin that were cut out with them; colours and alpha from 0 to 1."""
    light = a[..., :3].max(-1)
    clean = a.copy()
    clean[..., :3] *= np.minimum(1, 0.45 / np.maximum(light, 1e-3))[..., None]
    clean[..., 3] *= np.clip((0.66 - light) / 0.16, 0, 1) * np.clip((a[..., 3] - 0.12) / 0.2, 0, 1)
    return clean


def below(picture, top, soft=14):
    """The shut eyes were painted with the brows; the brows move by themselves."""
    column = Image.new("L", (1, picture.height))
    column.putdata([max(0, min(255, round((y - top) * 255 / soft))) for y in range(picture.height)])
    picture.putalpha(ImageChops.multiply(picture.getchannel("A"), column.resize(picture.size)))
    return picture


def main():
    boxes = {}
    for path in sorted((ART / "layers" / "ready").glob("*.png")):
        name, picture = path.stem[3:].replace("-", "_"), Image.open(path).convert("RGBA").crop((256, 0, 1280, 1536))
        if name == "eyebrow":
            picture = Image.fromarray((dark(np.asarray(picture, np.float32) / 255) * 255).round().astype(np.uint8))
        pack(name, picture, boxes)
    for path in sorted((ART / "parts").glob("*.png")):
        picture = Image.open(path).convert("RGBA")
        pack(path.stem, below(picture, 470) if path.stem == "eyes_closed" else picture, boxes)
    (HERE / "art" / "boxes.json").write_text(json.dumps(boxes, indent=1), encoding="utf-8")
    print(boxes)


if __name__ == "__main__":
    main()
