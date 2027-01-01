"""Take the white background away from the drawing: only white that touches the border goes."""
import sys
import numpy as np
import OpenImageIO as oiio
src, dst, test = sys.argv[1:4]
a = oiio.ImageBuf(src).get_pixels(oiio.FLOAT)[..., :3]
H, W = a.shape[:2]
light = a.min(-1) > .93
bg = np.zeros((H, W), bool); bg[0], bg[:, 0], bg[:, -1] = light[0], light[:, 0], light[:, -1]
def grow(m):
    n = m.copy(); n[1:] |= m[:-1]; n[:-1] |= m[1:]; n[:, 1:] |= m[:, :-1]; n[:, :-1] |= m[:, 1:]; return n
while True:
    n = bg.copy()
    for ax, rev in ((0, 0), (0, 1), (1, 0), (1, 1)):      # sweep whole runs at once
        v = np.flip(n, ax) if rev else n; l = np.flip(light, ax) if rev else light
        idx = np.arange(v.shape[ax]).reshape((-1, 1) if ax == 0 else (1, -1))
        stop = np.maximum.accumulate(np.where(~l, idx, -1), ax); seed = np.maximum.accumulate(np.where(v, idx, -1), ax)
        r = l & (seed > stop); n = n | (np.flip(r, ax) if rev else r)
    if (n == bg).all(): break
    bg = n
edge = grow(grow(grow(bg))) & ~bg
inner = ~bg & ~edge
colour, known = np.where(inner[..., None], a, 0), inner.astype(np.float32)
for _ in range(5):                                         # colour of the figure next to the edge
    s, k = colour.copy(), known.copy()
    for ax in (0, 1):
        for d in (1, -1): s += np.roll(colour * known[..., None], d, ax); k += np.roll(known, d, ax)
    new = (known == 0) & (k > 0); colour[new] = s[new] / k[new][:, None]; known[new] = 1
white = np.median(a[bg], 0); d = colour - white
alpha = np.clip(((a - white) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-4), 0, 1)
alpha = np.where(bg, 0, np.where(edge, alpha, 1)); rgb = np.where(edge[..., None], colour, a)
def save(p, x):
    sp = oiio.ImageSpec(W, H, x.shape[2], oiio.UINT8); sp.attribute("oiio:UnassociatedAlpha", 1)
    b = oiio.ImageBuf(sp); b.set_pixels(oiio.ROI(), np.clip(x, 0, 1).astype(np.float32).copy(order="C"))
    if not b.write(p): raise SystemExit(b.geterror())
save(dst, np.concatenate([rgb, alpha[..., None]], -1))
save(test, rgb * alpha[..., None] + np.array([.16, .55, .35]) * (1 - alpha[..., None]))
print("background", round(float(bg.mean()), 3), "edge pixels", int(edge.sum()), "white", np.round(white * 255))
