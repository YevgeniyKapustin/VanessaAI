"""Her body down to the waist without the arms, and the upper arm apart.

The upper part is the mended coat, below it goes on in the longer painting (body.png),
which holds the same figure at 0.66 of the size. Run after pack_art.py and pack_arms.py.
"""

import json

import cv2
import numpy as np
from PIL import Image
from pack_arms import ART, HERE, KEPT, cut, even, save
from pack_art import dark
from scipy import ndimage as nd

SCALE, SHIFT, TALL = 0.66, 174, 1860
MIRROR = 1030  # the middle of the coat is at 515
# the seam of the right sleeve in body.png, from the shoulder to the armpit
SEAM = [(682, 800), (720, 780), (760, 762), (800, 745), (850, 733), (900, 722), (950, 712), (990, 708), (1013, 706), (1240, 706)]
# the middle of the right arm in body.png: over the shoulder, the shoulder, the elbow, the end of the picture
MIDDLE = [(684, 800), (735, 797), (1170, 793), (1528, 841)]
SHOULDER = MIDDLE[1][::-1]
EDGE = 8  # clear cloth around the sleeve, in the drawing


def units(x, y):
    return (x - SHIFT) / SCALE, y / SCALE


def ready(name):
    a = np.asarray(Image.open(ART / "layers" / "ready" / f"{name}.png").convert("RGBA").crop((256, 0, 1280, 1536)), np.float32) / 255
    return np.pad(a, ((0, TALL - 1536), (0, 0), (0, 0)))


def flat(a):
    return np.dstack([a[..., :3] * a[..., 3:], a[..., 3]])


def mixed(a, b, share):
    out = flat(a) * (1 - share[..., None]) + flat(b) * share[..., None]
    out[..., :3] = (out[..., :3] / np.maximum(out[..., 3:], 1e-3)).clip(0, 1)
    return out


def sleeve(body):
    """The painted arm laid straight as one strip: art/sleeve.png and how wide it is along the way.

    A row of the picture is a place along the arm, from the shoulder down; outside is at the left.
    """
    rows = np.arange(MIDDLE[0][0], MIDDLE[-1][0], 0.5)
    middle = np.interp(rows, [p[0] for p in MIDDLE], [p[1] for p in MIDDLE])
    seam = np.interp(rows, [p[0] for p in SEAM], [p[1] for p in SEAM])
    sides = []
    for y, x, near in zip(rows, middle, seam):
        line = body[int(y), :, 3] > 0.5
        out = int(x) + int(np.argmin(line[int(x):int(x) + 160]))
        gap = int(x) - int(np.argmin(line[int(x) - 120:int(x) + 1][::-1]))
        sides.append((out - 1, max(near, gap + 1) if y > 1013 else near))
    sides = np.array(sides, np.float32)
    pit = (rows > 960) & (rows < 1110)  # the armpit: the side goes on evenly past it
    sides[pit, 1] = np.interp(rows[pit], [960, 1110], sides[[np.argmax(rows >= 960), np.argmax(rows >= 1110)], 1])
    sides = nd.gaussian_filter1d(sides, 14, axis=0)
    wide = 170
    across = np.linspace(0, 1, wide, dtype=np.float32)
    margin = EDGE * SCALE
    left, right = sides[:, :1] + margin, sides[:, 1:] - margin
    xs = left + (right - left) * across
    ys = np.repeat(rows[:, None].astype(np.float32), wide, 1)
    colour = cv2.remap(even(body, 1.0)[..., :3], xs.astype(np.float32), ys, cv2.INTER_LINEAR)
    # the painted folds of a straight elbow curl up when it bends, the start melts into the shoulder
    calm = np.exp(-(((rows - MIDDLE[2][0]) / 90) ** 2))[:, None, None]
    colour = colour * (1 - calm) + cv2.GaussianBlur(colour, (0, 0), 26) * calm
    span = (sides[:, 0] - sides[:, 1]) / SCALE + 2 * EDGE
    inside = np.minimum(across, 1 - across) * span[:, None] - EDGE  # units from the edge of the cloth
    colour = colour * (0.3 + 0.7 * np.clip(inside / 5, 0, 1))[..., None]
    strip = np.dstack([colour, np.clip(inside / 2.2 + 0.5, 0, 1)])
    strip[..., 3] *= np.clip((rows - rows[0]) / 30, 0, 1)[:, None]
    size = (wide, round(len(rows) * 0.5 / SCALE * KEPT))
    Image.fromarray((cv2.resize(strip, size, interpolation=cv2.INTER_AREA).clip(0, 1) * 255).astype(np.uint8)).save(HERE / "art" / "sleeve.png")
    at = np.linspace(0, len(rows) - 1, 40).astype(int)
    lengths = {"over": (MIDDLE[1][0] - MIDDLE[0][0]) / SCALE, "upper": (MIDDLE[2][0] - MIDDLE[1][0]) / SCALE, "fore": (MIDDLE[3][0] - MIDDLE[2][0]) / SCALE}
    shape = {"sides": [[round(float((middle[i] - sides[i, 0]) / SCALE), 1), round(float((middle[i] - sides[i, 1]) / SCALE), 1)] for i in at], "edge": EDGE, **{k: round(v) for k, v in lengths.items()}}
    (HERE / "art" / "sleeve.json").write_text(json.dumps(shape), encoding="utf-8")
    print("sleeve", size, shape)


def main():
    body = cut(Image.open(ART / "body.png"))
    long = cv2.warpAffine(flat(body), np.float32([[1 / SCALE, 0, -SHIFT / SCALE], [0, 1 / SCALE, 0]]), (1200, TALL), flags=cv2.INTER_CUBIC).clip(0, 1)
    long[..., :3] = (long[..., :3] / np.maximum(long[..., 3:], 1e-3)).clip(0, 1)
    x, y = np.meshgrid(np.arange(1200, dtype=np.float32), np.arange(TALL, dtype=np.float32))
    seam = np.interp(y / SCALE * 0 + y, [units(0, p[0])[1] for p in SEAM], [units(p[1], 0)[0] for p in SEAM])
    boxes = json.loads((HERE / "art" / "boxes.json").read_text(encoding="utf-8"))

    sx, sy = units(*SHOULDER)
    sleeve(body)

    # the coat: what the hair and the arms hid is taken from the other half
    other = np.zeros_like(long)
    other[:, 1:MIRROR + 1] = long[:, 1:MIRROR + 1][:, ::-1]
    warm = nd.gaussian_filter(((long[..., 0] - long[..., 2] > 0.05) & (long[..., 3] > 0.5) & (x < 330) & (y > 1000)).astype(np.float32), 1.5) > 0.5
    parts, count = nd.label(warm)
    hair = parts == 1 + int(np.argmax(nd.sum_labels(warm, parts, range(1, count + 1))))
    under = np.clip(nd.gaussian_filter(nd.binary_dilation(hair, iterations=8).astype(np.float32), 5), 0, 1)
    side = np.clip((330 - x) / 40, 0, 1) * (y > 1480)
    low = mixed(long, other, np.maximum(under, side))[:, :1024]
    step = np.clip((y[:, :1024] - 1370) / 100, 0, 1)
    coat = mixed(ready("03-coat"), low, step)
    # a little of the side goes on under the arm: no gap opens there when the arm moves off
    spare = 46 * np.clip((1535 - y[:, :1024]) / 240, 0, 1) * np.clip((y[:, :1024] - 1090) / 60, 0, 1)
    for mask_x in (x[:, :1024], MIRROR - x[:, :1024]):
        cap = np.clip((1 - np.hypot(mask_x - sx, y[:, :1024] - sy) / 44) * 5, 0, 1)  # as wide as the arm: it never looks out from under it
        keep = np.clip(seam[:, :1024] + spare - mask_x + 0.5, 0, 1)
        coat[..., 3] *= np.maximum(np.maximum(np.clip((sy - 46 - y[:, :1024]) / 34, 0, 1), cap), keep)
    below = np.clip((y[:, :1024] - 1090) / 60, 0, 1)
    keep_box(mixed(coat, even(coat), below), "coat", boxes)

    lock = long.copy()
    lock[..., 3] *= long[..., :3].max(-1) < 0.5  # the paper between the thin ends of the hair
    lock[..., 3] *= np.clip(nd.gaussian_filter(nd.binary_dilation(hair, iterations=1).astype(np.float32), 1.2) * 1.6 - 0.3, 0, 1)
    keep_box(mixed(dark(ready("11-front-hair")), lock[:, :1024], np.clip((y[:, :1024] - 1380) / 90, 0, 1)), "front_hair", boxes)
    (HERE / "art" / "boxes.json").write_text(json.dumps(boxes, indent=1), encoding="utf-8")
    print("coat", boxes["coat"], "hair", boxes["front_hair"], "shoulder", (round(MIRROR - sx), round(sy)))


def keep_box(layer, name, boxes):
    found = {}
    ys, xs = np.nonzero(layer[..., 3] > 0.02)
    save(name, layer, (0, 0), 1.0, found)
    boxes[name] = [int(max(0, xs.min() - 2)), int(max(0, ys.min() - 2)), *found[name][:2]]


if __name__ == "__main__":
    main()
