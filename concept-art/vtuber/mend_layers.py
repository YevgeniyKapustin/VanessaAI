"""Mend the layers See-through cut from the drawing.

Whatever is seen in the drawing is taken from the drawing itself, only what was
hidden stays as the program painted it, matched in colour to what is next to it.
Reads vanessa-cutout.png and layers/, writes layers/ready/ (1536x1536).
"""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = Path(__file__).parent
RAW, READY = HERE / "layers", HERE / "layers" / "ready"
SIZE = 1536
# From the back to the front. The nose is left in the face: apart it has an edge.
ORDER = ["back hair", "collar back", "neck", "coat", "ears", "face", "mouth",
         "eyewhite", "irides", "eyelash", "eyebrow", "front hair"]
# Small things over the face: they keep a rim of the skin around them.
FEATURES = ["mouth", "eyewhite", "irides", "eyelash", "eyebrow"]
# The opening of the collar in the 1024 px layer: tips, corners and the end of the V.
OPENING = [(376, 486), (384, 524), (473, 577), (517, 708), (521, 708), (578, 577), (650, 522), (660, 486)]


def drawing():
    cut = np.asarray(Image.open(HERE / "vanessa-cutout.png").convert("RGBA"), np.float32)
    pad = (SIZE - cut.shape[1]) // 2
    return np.pad(cut, ((0, 0), (pad, pad), (0, 0)))


def raw(name):
    im = Image.open(RAW / f"{name}.png").convert("RGBA")
    a = np.asarray(im, np.float32).copy()
    a[..., :3] *= a[..., 3:] / 255
    a = cv2.resize(a, (SIZE, SIZE), interpolation=cv2.INTER_CUBIC).clip(0, 255)
    a[..., :3] = (a[..., :3] / np.maximum(a[..., 3:] / 255, 1e-3)).clip(0, 255)
    return a


def split_collar(coat, src):
    """The dark lining behind the neck apart from the front of the coat."""
    area = np.zeros((SIZE, SIZE), np.uint8)
    cv2.fillPoly(area, [np.round(np.array(OPENING) * SIZE / 1024).astype(np.int32)], 1)
    light = cv2.GaussianBlur(coat[..., :3].mean(-1), (0, 0), 1.2)
    dark = (area > 0) & (light < 34) & (coat[..., 3] > 128)
    parts, _ = nd.label(dark)
    seed = parts[int(540 * 1.5), int(512 * 1.5)]
    high = np.arange(SIZE)[:, None] < 577 * 1.5
    skin = (src[..., 0] - src[..., 2] > 45) & (area > 0)
    inside = ((parts == seed) & high) | skin
    rim = nd.binary_dilation(inside, iterations=9) & (np.arange(SIZE)[:, None] < 512 * 1.5)
    inside = nd.binary_fill_holes(nd.binary_closing(inside | rim, iterations=4))
    soft = cv2.GaussianBlur(inside.astype(np.float32), (0, 0), 0.8)
    back, front = coat.copy(), coat.copy()
    front[..., 3] *= 1 - soft
    under = nd.binary_dilation(inside, iterations=14)
    back[..., 3] = np.minimum(coat[..., 3], cv2.GaussianBlur(under.astype(np.float32), (0, 0), 1) * 255)
    return back, front


def spread(values, weight):
    """Carry colours from the places where they are known into the rest."""
    out, have = np.zeros_like(values), np.zeros(weight.shape, np.float32)
    for sigma in (3, 8, 20, 50, 120, 300):
        small = max(1, sigma // 8)
        dims = (SIZE // small, SIZE // small)
        w = cv2.GaussianBlur(cv2.resize(weight, dims, interpolation=cv2.INTER_AREA), (0, 0), sigma / small)
        v = cv2.GaussianBlur(cv2.resize(values * weight[..., None], dims, interpolation=cv2.INTER_AREA), (0, 0), sigma / small)
        w, v = cv2.resize(w, (SIZE, SIZE)), cv2.resize(v, (SIZE, SIZE))
        take = (1 - have) * np.clip(w / 0.15, 0, 1)
        out += take[..., None] * v / np.maximum(w, 1e-6)[..., None]
        have += take
    return out / np.maximum(have, 1e-3)[..., None]


def owners(layers, src):
    """Which layer every seen pixel of the drawing belongs to."""
    own = np.full((SIZE, SIZE), -1)
    for i, name in enumerate(ORDER):
        own[layers[name][..., 3] > 128] = i
    lost = (own < 0) & (src[..., 3] > 0)
    near = nd.distance_transform_edt(own < 0, return_distances=False, return_indices=True)
    own[lost] = own[near[0][lost], near[1][lost]]
    own[src[..., 3] == 0] = -1
    return own, lost


def tidy(own, layers, src):
    """Give the pixels along a border to the side whose colour they have."""
    big = [i for i, n in enumerate(ORDER) if n not in FEATURES]
    inner = np.isin(own, big) & (src[..., 3] > 0)
    cost = np.full((len(big), SIZE, SIZE), np.inf, np.float32)
    border = np.zeros((SIZE, SIZE), bool)
    for k, i in enumerate(big):
        mine = own == i
        sure = nd.binary_erosion(mine, iterations=4).astype(np.float32)
        w = cv2.GaussianBlur(sure, (0, 0), 5)
        mean = cv2.GaussianBlur(src[..., :3] * sure[..., None], (0, 0), 5) / np.maximum(w, 1e-6)[..., None]
        near = nd.binary_dilation(mine, iterations=5)
        border |= near & ~mine
        ok = near & (w > 0.01)
        # a pixel changes hands only when the other side is clearly nearer in colour
        cost[k][ok] = (np.abs(src[..., :3] - mean).sum(-1) + 45 * ~mine)[ok]
    band = nd.binary_dilation(border, iterations=5) & inner & np.isfinite(cost.min(0))
    best = np.array(big)[cost.argmin(0)]
    new = own.copy()
    new[band] = best[band]
    hair, coat = ORDER.index("front hair"), ORDER.index("coat")
    rows = np.arange(SIZE)[:, None]
    tip = nd.binary_dilation(own == coat, iterations=30) & (new == hair) & (rows > 700) & (rows < 900)
    soft = cv2.GaussianBlur(src[..., :3], (0, 0), 1.2)
    grey = tip & (soft.mean(-1) > 26) & (soft[..., 0] - soft[..., 2] < 0.3 * soft.mean(-1))
    parts, count = nd.label(nd.binary_dilation(grey, iterations=2))
    sizes = nd.sum_labels(grey, parts, range(1, count + 1))
    grey &= np.isin(parts, 1 + np.flatnonzero(sizes > 80))
    from_here = np.maximum.accumulate(nd.binary_dilation(grey, iterations=3), axis=1)
    new[tip & from_here] = coat  # the tip of the collar that sticks into the hair
    crumbs = np.zeros((SIZE, SIZE), bool)
    for i in big:
        parts, count = nd.label(new == i)
        sizes = nd.sum_labels(new == i, parts, range(1, count + 1))
        crumbs |= np.isin(parts, 1 + np.flatnonzero(sizes < 400))
    whole = np.isin(new, big) & ~crumbs
    near = nd.distance_transform_edt(~whole, return_distances=False, return_indices=True)
    new[crumbs] = new[near[0][crumbs], near[1][crumbs]]
    for i in big:  # every layer keeps the mixed pixels of its edge
        edge = nd.binary_dilation(new == i, iterations=2) & (new < i) & (new >= 0)
        new[edge] = i
    for i in big:  # what is given away leaves the upper layer, what is gained joins it
        gain, loss = (new == i) & (own != i), (own == i) & (new < i)
        a = layers[ORDER[i]][..., 3]
        a[gain] = np.maximum(a[gain], src[..., 3][gain])
        a[loss] = 0
        touched = nd.binary_dilation(gain | loss, iterations=2)
        a[touched] = cv2.GaussianBlur(a, (0, 0), 0.8)[touched]
    return new


def bleed(layer, floor=90):
    """Carry the colour of a layer out over its see-through edge."""
    near = nd.distance_transform_edt(layer[..., 3] < floor, return_distances=False, return_indices=True)
    layer[..., :3] = layer[near[0], near[1], :3]


def mended(layers, src):
    for name in ORDER:
        bleed(layers[name])
    for name in FEATURES:
        a = layers[name][..., 3]
        above = [layers[n][..., 3] > 60 for n in FEATURES[FEATURES.index(name) + 1:]]
        rim = (a < 60) & ~np.any([np.zeros(a.shape, bool), *above], axis=0)
        layers[name][rim, :3] = src[rim, :3]
        wide = nd.binary_dilation(a > 60, iterations=1 if name == "eyewhite" else 4)
        layers[name][..., 3] = np.maximum(a, cv2.GaussianBlur(wide.astype(np.float32), (0, 0), 1.2) * 255)
    own, lost = owners(layers, src)
    own = tidy(own, layers, src)
    for i, name in enumerate(ORDER):
        layer, mine = layers[name], own == i
        layer[..., 3][mine & lost] = src[..., 3][mine & lost]
        layer[..., 3] = np.minimum(layer[..., 3], src[..., 3])
        sure = nd.binary_erosion(mine, iterations=3).astype(np.float32)
        if name == "back hair":
            strands = nd.binary_erosion(own == ORDER.index("front hair"), iterations=8).astype(np.float32)
            known = src[..., :3] * np.where(sure > 0, 1, 0.62)[..., None]
            tone = spread(known, np.maximum(sure, strands * 0.25))
            light = layer[..., :3].mean(-1)
            detail = light - cv2.GaussianBlur(light, (0, 0), 14)
            hidden = tone * (1 + detail / 70).clip(0.55, 1.5)[..., None]
        elif sure.sum() > 200:
            hidden = layer[..., :3] + spread(src[..., :3] - layer[..., :3], sure)
        else:
            hidden = layer[..., :3]
        if name in FEATURES:  # the rim shows the skin of the drawing itself
            over = nd.binary_dilation(mine, iterations=5) & (own <= i)
            mine = mine | over
        layer[..., :3] = np.where(mine[..., None], src[..., :3], hidden).clip(0, 255)
    return own


def together(layers, names=ORDER):
    out = np.zeros((SIZE, SIZE, 4), np.float32)
    for name in names:
        a = layers[name][..., 3:] / 255
        out[..., :3] = layers[name][..., :3] * a + out[..., :3] * (1 - a)
        out[..., 3:] = 255 * a + out[..., 3:] * (1 - a)
    return out


def main():
    src = drawing()
    layers = {n: raw({"coat": "topwear"}.get(n, n)) for n in ORDER if n != "collar back"}
    layers["collar back"], layers["coat"] = split_collar(layers["coat"], src)
    own = mended(layers, src)
    for _ in range(3):  # soft edges mix with what is under them: even them out
        left = src[..., :3] * (src[..., 3:] / 255) - together(layers)[..., :3]
        for i, name in enumerate(ORDER):
            a = layers[name][..., 3] / 255
            m = (own == i) & (a > 0.6)
            layers[name][..., :3][m] = (layers[name][..., :3][m] + (left[m] / a[m][:, None]).clip(-25, 25)).clip(0, 255)
    READY.mkdir(exist_ok=True)
    for i, name in enumerate(ORDER):
        Image.fromarray(layers[name].round().astype(np.uint8)).save(READY / f"{i:02}-{name.replace(' ', '-')}.png")
    d = np.abs(src[..., :3] * (src[..., 3:] / 255) - together(layers)[..., :3]).max(-1)[src[..., 3] > 0]
    print(f"differs from the drawing: mean {d.mean():.2f}, over 40: {(d > 40).mean():.3%}")


if __name__ == "__main__":
    main()
