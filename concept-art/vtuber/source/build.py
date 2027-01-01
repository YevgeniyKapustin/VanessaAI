"""Move the eyes and mouths of the sheet onto the drawing; save parts, a check sheet and the demo page."""
import base64, os, sys
import numpy as np
import OpenImageIO as oiio

SHEET, DRAWING, CUTOUT, OUT, PAGE, CHECK = sys.argv[1:7]
OX, OY, N = 274, 336, 480
NAMES = {2: "eyes_closed", 3: "mouth_half", 4: "mouth_ah", 5: "mouth_ee", 6: "mouth_oh"}

def load(p):
    return oiio.ImageBuf(p).get_pixels(oiio.FLOAT)[..., :3].copy()

def save(p, a):
    spec = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT8)
    spec.attribute("oiio:UnassociatedAlpha", 1)  # the colours are not multiplied by alpha
    b = oiio.ImageBuf(spec)
    b.set_pixels(oiio.ROI(), np.clip(a, 0, 1).astype(np.float32).copy(order="C"))
    if not b.write(p): raise SystemExit(b.geterror())

def blob(cx, cy, rx, ry, soft):
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    d = ((np.abs(x - cx) / rx) ** 4 + (np.abs(y - cy) / ry) ** 4) ** .25
    t = np.clip((1 - d) * min(rx, ry) / soft, 0, 1)
    return t * t * (3 - 2 * t)

EYES = np.maximum(blob(135, 172, 80, 82, 10), blob(341, 172, 76, 82, 10))
MOUTH = blob(239, 400, 150, 110, 24) * np.clip((479 - np.arange(N, dtype=np.float32)) / 8, 0, 1)[:, None]
sheet, full = load(SHEET), load(DRAWING)
face = full[OY:OY + N, OX:OX + N]
os.makedirs(OUT, exist_ok=True)
faces, parts = [face], {}
for k, name in NAMES.items():
    r, c = divmod(k - 1, 3); y, x = 21 + 502 * r, 24 + 504 * c
    mask = EYES if name.startswith("eyes") else MOUTH
    ring = (mask > .02) & (mask < .6)
    best = None
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            s = sheet[y + dy:y + dy + N, x + dx:x + dx + N]
            s = s if s.shape == face.shape else np.pad(s, ((0, N - s.shape[0]), (0, N - s.shape[1]), (0, 0)), mode="edge")
            off = np.median((face - s)[ring], axis=0); e = float(np.abs(face - s - off)[ring].mean())
            if best is None or e < best[0]: best = (e, dy, dx, off, s)
    e, dy, dx, off, s = best
    part = np.clip(s + off, 0, 1); m = mask[..., None]
    faces.append(face * (1 - m) + part * m)
    print(f"{name}: shift {dy},{dx}  colour {np.round(off * 255, 1)}  seam difference {e * 255:.1f} of 255")
    rgba = np.zeros(full.shape[:2] + (4,), np.float32)
    rgba[OY:OY + N, OX:OX + N] = np.concatenate([part * (m > 0), m], -1)
    save(f"{OUT}/{name}.png", rgba)
    save(f"{OUT}/_{name}.png", rgba[OY:OY + N, OX:OX + N]); parts[name] = f"{OUT}/_{name}.png"
save(f"{CHECK}/check.png", np.concatenate([np.concatenate(faces[:3], 1), np.concatenate(faces[3:], 1)], 0))
zoom = lambda a, y, x: np.kron(a[y:y + 240, x:x + 400], np.ones((2, 2, 1), np.float32))
save(f"{CHECK}/zoom.png", np.concatenate([zoom(faces[1], 80, 40), zoom(faces[3], 240, 40)], 1))
uri = lambda p: "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()
html = open("demo.template.html", encoding="utf-8").read().replace("%%BASE%%", uri(CUTOUT))
for n, p in parts.items(): html = html.replace(f"%%{n}%%", uri(p)); os.remove(p)
open(PAGE, "w", encoding="utf-8").write(html); print("page", len(html) // 1024, "KB")
