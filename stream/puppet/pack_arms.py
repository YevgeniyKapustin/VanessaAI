"""The cuff of her sleeve out of the painted sheet: its near side and the dark inside behind the wrist.

The hands themselves are not pictures, they are drawn by hand.js. The tools for cutting are used by pack_body.py too.
Writes art/arms.json: name -> [width, height, joint x, joint y] in units of the drawing.
"""

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

HERE = Path(__file__).parent
ART = HERE.parent.parent / "concept-art" / "vtuber"
UNIT, KEPT = 1.86, 0.75  # a pixel of the sheet in the drawing; pictures are kept at 3/4 of the drawing
# the cuff of the arm with the raised finger: its near edge and its far edge
NEAR = [(699, 736), (704, 742), (712, 746.5), (725, 751), (740, 755), (755, 757), (768, 757.5), (777, 755.5), (783, 751), (788, 746)]
FAR = [(785, 754), (780, 747), (770, 742), (750, 736), (730, 732), (714, 731.5), (705, 733), (699, 738)]


def cut(sheet):
    """Colour and alpha: white that touches the border is the background. Cut at twice the size: the edge has no steps."""
    twice = sheet.convert("RGB").resize((sheet.width * 2, sheet.height * 2), Image.BICUBIC)
    a = np.asarray(twice, np.float32) / 255
    parts, _ = nd.label(a.min(-1) > 0.93)
    edge = np.unique(np.concatenate([parts[0], parts[-1], parts[:, 0], parts[:, -1]]))
    big = 1 + np.flatnonzero(nd.sum_labels(np.ones(parts.shape), parts, range(1, parts.max() + 1)) > 640)
    ground = np.isin(parts, [n for n in {*edge, *big} if n]) & (a.min(-1) > 0.93)
    rim = nd.binary_dilation(ground, iterations=4) & ~ground
    solid = ~ground & ~rim
    near = nd.distance_transform_edt(~solid, return_distances=False, return_indices=True)
    colour = nd.gaussian_filter(a[near[0], near[1]], (2.0, 2.0, 0))
    alpha = np.clip((nd.gaussian_filter((~ground).astype(np.float32), 1.8) - 0.5) / 0.4, 0, 1)
    flat = np.dstack([np.where(rim[..., None], colour, a) * alpha[..., None], alpha])
    flat = cv2.resize(flat, (sheet.width, sheet.height), interpolation=cv2.INTER_AREA)
    return np.dstack([(flat[..., :3] / np.maximum(flat[..., 3:], 1e-3)).clip(0, 1), flat[..., 3]])


def warp(part, matrix, size):
    flat = np.dstack([part[..., :3] * part[..., 3:], part[..., 3]])
    out = cv2.warpAffine(flat, np.float32(matrix), size, flags=cv2.INTER_CUBIC).clip(0, 1)
    out[..., :3] = (out[..., :3] / np.maximum(out[..., 3:], 1e-3)).clip(0, 1)
    return out


def skin(part):
    """The hand without its sleeve: skin and the brown line around it."""
    warm = (part[..., 0] - part[..., 2] > 0.13) & (part[..., 3] > 0.5)
    labels, count = nd.label(nd.binary_opening(warm, iterations=1))
    sizes = nd.sum_labels(warm, labels, range(1, count + 1))
    return nd.binary_fill_holes(labels == 1 + int(np.argmax(sizes)))


def even(part, sigma=3.0):
    """A dark edge without steps and paper: the sheets were enlarged and the cloth drawn out."""
    alpha = nd.gaussian_filter(part[..., 3], sigma)
    bad = (part[..., 3] < 0.9) | (nd.maximum_filter(part[..., :3].max(-1), 3) > 0.5)
    near = nd.distance_transform_edt(bad, return_distances=False, return_indices=True)
    colour = part[near[0], near[1], :3]
    calm = np.clip(nd.gaussian_filter(nd.binary_dilation(bad, iterations=3).astype(np.float32), 1.5), 0, 1)[..., None]
    colour = colour * (1 - calm) + nd.gaussian_filter(colour, (3, 3, 0)) * calm
    return np.dstack([colour, np.clip((alpha - 0.5) * sigma * 1.6 + 0.5, 0, 1)])


def save(name, part, joint, unit, boxes, tall=None):
    """Crop to what is painted and keep the joint; `tall` is a unit of its own for the height."""
    ys, xs = np.nonzero(part[..., 3] > 0.02)
    y0, y1, x0, x1 = max(0, ys.min() - 2), ys.max() + 3, max(0, xs.min() - 2), xs.max() + 3
    part, tall = part[y0:y1, x0:x1], tall or unit
    w, h = part.shape[1] * unit, part.shape[0] * tall
    flat = np.dstack([part[..., :3] * part[..., 3:], part[..., 3]])
    size = (max(1, round(w * KEPT)), max(1, round(h * KEPT)))
    flat = cv2.resize(flat, size, interpolation=cv2.INTER_AREA if unit * KEPT < 1 else cv2.INTER_CUBIC).clip(0, 1)
    flat[..., :3] = (flat[..., :3] / np.maximum(flat[..., 3:], 1e-3)).clip(0, 1)
    Image.fromarray((flat * 255).round().astype(np.uint8)).save(HERE / "art" / f"{name}.png")
    boxes[name] = [round(float(v), 1) for v in (w, h, (joint[0] - x0) * unit, (joint[1] - y0) * tall)]


def cuff(sheet, boxes):
    """The end of the sleeve: its near side, melting into the cloth, and the dark inside behind the wrist."""
    shape, lean, lip = sheet.shape[:2], 0.098, np.array([741, 755])
    line = np.interp(np.arange(shape[1]), [p[0] for p in NEAR], [p[1] for p in NEAR])
    near = sheet.copy()
    near[skin(sheet) & (np.arange(shape[0])[:, None] < line + 2), 3] = 0
    near[..., 3] *= np.clip(np.arange(shape[0])[:, None] - line + 0.5, 0, 1)
    near[:, :655, 3] = near[:, 800:, 3] = 0
    big = Image.new("RGBA", (shape[1] * 4, shape[0] * 4))
    ring = [(x * 4, y * 4) for x, y in NEAR[:-1] + FAR]
    ImageDraw.Draw(big).polygon(ring, fill=(15, 12, 15, 255))
    ImageDraw.Draw(big).line([(x * 4, y * 4) for x, y in FAR], fill=(52, 44, 50, 255), width=9)
    back = np.asarray(big.resize((shape[1], shape[0]), Image.LANCZOS), np.float32) / 255
    c, s = np.cos(lean), np.sin(lean)
    turn = [[c, s, 300 - lip[0] * c - lip[1] * s], [-s, c, 100 + lip[0] * s - lip[1] * c]]
    near, back = even(warp(near, turn, (600, 420)), 1.6), warp(back, turn, (600, 420))
    near[..., 3] *= np.clip((127 - np.arange(420)[:, None]) / 17, 0, 1)
    save("cuff_near", near, (300, 100), UNIT, boxes)
    save("cuff_far", back, (300, 100), UNIT, boxes)


def main():
    boxes = {}
    cuff(cut(Image.open(ART / "arms-3.png")), boxes)
    (HERE / "art" / "arms.json").write_text(json.dumps(boxes, indent=1), encoding="utf-8")
    print(boxes)


if __name__ == "__main__":
    main()
