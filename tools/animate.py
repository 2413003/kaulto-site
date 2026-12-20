#!/usr/bin/env python3
"""Make the animated picture for a Kaulto story. Read ANIMATIONS.md first.

Write a short script outside the repository, for example:

    import sys
    sys.path.insert(0, "REPO/tools")
    from animate import *
    pack = cutout(fetch("Golden Virginia UK duty free 2025.jpg", "pack.jpg"))
    look(pack)
    split("imperial-carve-up", pack, "#d9a02b")

Every recipe writes three files to assets/animations/: NAME.mp4 (the loop), NAME.jpg (the still shown
before it plays and where motion is off) and NAME-500.jpg. It prints a check and the path of a contact
sheet to look at. Needs ffmpeg and: pip install numpy opencv-python-headless onnxruntime
"""
import hashlib
import math
import os
import pathlib
import subprocess
import sys
import tempfile
import time

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "animations"
W, H, FPS = 1280, 720, 25
MAX_KB = 1800
UA = "KaultoNewsDesk/1.0 (https://kaulto.com)"
MODEL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"  # Apache 2.0
MODEL_SHA = "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a"
TAU = 2 * math.pi
SAFE = 1060  # the site crops the sides on cards, so keep what matters within the middle 1060 pixels


# ---------- getting pictures in ----------
def curl(url, path, seconds):
    subprocess.run(["curl", "-sSL", "-m", str(seconds), "-A", UA, "-o", str(path), url], capture_output=True)


def fetch(name, path):
    """Download a Wikimedia Commons photo by file name. Commons limits shared addresses, so this waits and retries."""
    sys.path.insert(0, str(ROOT))
    import build
    for n in range(12):
        curl(build.commons(name, 1920 if n % 4 == 3 else 1280), path, 60)
        if cv2.imread(str(path)) is not None:
            return str(path)
        time.sleep(4 + 3 * n)
    raise SystemExit(f"Could not download {name}")


def load(im):
    if isinstance(im, (str, pathlib.Path)):
        path, im = im, cv2.imread(str(im))
        if im is None:
            raise SystemExit(f"Not a photo: {path}")
    return im


def cover(im, focus=(.5, .5), zoom=1.0):
    """Fill the frame with a photo, keeping `focus` (0 to 1 across and down) as near the middle as it can."""
    im = load(im)
    h, w = im.shape[:2]
    k = max(W / w, H / h) * zoom
    cw, ch = W / k, H / k
    x = min(max(focus[0] * w - cw / 2, 0), w - cw)
    y = min(max(focus[1] * h - ch / 2, 0), h - ch)
    crop = im[round(y):round(y + ch), round(x):round(x + cw)]
    return cv2.resize(crop, (W, H), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)


def bgr(colour):
    c = colour.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (4, 2, 0))


def backdrop(back):
    """A hex colour becomes a sheet of coloured paper under soft light; a photo fills the frame."""
    if not (isinstance(back, str) and back.startswith("#")):
        return cover(back)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    light = 1.05 - .22 * np.hypot((xx - W * .36) / W, (yy - H * .28) / H)
    grain = np.random.default_rng(7).normal(0, 1.8, (H, W)).astype(np.float32)
    sheet = np.float32(bgr(back)) * light[..., None] + grain[..., None]
    return sheet.clip(0, 255).astype(np.uint8)


_session = None


def _matte(im):
    global _session
    if _session is None:
        path = pathlib.Path.home() / ".cache" / "kaulto" / "isnet-general-use.onnx"
        path.parent.mkdir(parents=True, exist_ok=True)
        good = lambda: path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == MODEL_SHA
        for n in range(3):
            if good():
                break
            curl(MODEL, path, 400)
        if not good():
            raise SystemExit("Could not download the cut-out model")
        import onnxruntime
        _session = onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    x = cv2.cvtColor(cv2.resize(im, (1024, 1024), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32)
    x = (x / max(x.max(), 1) - .5).transpose(2, 0, 1)[None]
    y = _session.run(None, {_session.get_inputs()[0].name: x})[0][0, 0]
    y = (y - y.min()) / max(y.max() - y.min(), 1e-6)
    return cv2.resize(y, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC).clip(0, 1)


def cutout(photo, box=None, solid=True, keep=1):
    """Cut the main object out of a photo. `box` (x0, y0, x1, y1, each 0 to 1) crops to it first.
    solid=False leaves real holes open (a wheel, a handle); keep is how many separate pieces to keep."""
    im = load(photo)
    if box:
        h, w = im.shape[:2]
        im = im[round(box[1] * h):round(box[3] * h), round(box[0] * w):round(box[2] * w)]
    a = ((_matte(im) - .2) / .65).clip(0, 1)
    core = (a > .5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(core)
    order = 1 + np.argsort(-stats[1:, cv2.CC_STAT_AREA])[:keep]
    core = np.isin(lab, order).astype(np.uint8)
    if solid:
        edges, _ = cv2.findContours(core, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(core, edges, -1, 1, cv2.FILLED)
    near = cv2.dilate(core, np.ones((7, 7), np.uint8))
    inside = cv2.erode(core, np.ones((5, 5), np.uint8))
    a = np.maximum(a * near, inside)
    a = cv2.erode(a.astype(np.float32), np.ones((3, 3), np.uint8))
    # soft edge pixels take the colour of the object beside them, so no old background shows round it
    _, lab = cv2.distanceTransformWithLabels(1 - inside, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    table = np.zeros((lab.max() + 1, 3), np.uint8)
    table[lab[inside == 1]] = im[inside == 1]
    im = np.where((a < .98)[..., None], table[lab], im)
    ys, xs = np.where(a > .02)
    cut = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
    return np.dstack([im, (a * 255).astype(np.uint8)])[cut].copy()


def look(*sprites):
    """Save cut-outs side by side on a coloured background, to check them by eye."""
    sheet = np.hstack([put(backdrop("#c8452f"), s, W / 2, H / 2, min(560, 1000 * s.shape[0] / s.shape[1])) for s in sprites])
    path = pathlib.Path(tempfile.gettempdir()) / "cutouts.jpg"
    cv2.imwrite(str(path), cv2.resize(sheet, (1600, round(1600 * H / sheet.shape[1])), interpolation=cv2.INTER_AREA))
    print(f"Look at {path}")


def mono(im, contrast=1.15):
    """Black and white. Makes cut-outs from different photos sit together, as in a newspaper montage."""
    g = cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2GRAY).astype(np.float32)
    g = ((g - 128) * contrast + 132).clip(0, 255).astype(np.uint8)
    return np.dstack([g, g, g] + ([im[..., 3]] if im.shape[2] == 4 else []))


# ---------- drawing ----------
_fitted = {}


def _fit(sprite, height, blur):
    key = (id(sprite), round(height, 1), round(blur, 1))
    if key not in _fitted:
        h, w = sprite.shape[:2]
        k = height / h
        a = sprite[..., 3:].astype(np.uint16)
        s = np.dstack([(sprite[..., :3] * a // 255).astype(np.uint8), sprite[..., 3]])
        s = cv2.resize(s, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        pad = 2 + math.ceil(blur * 3)
        s = cv2.copyMakeBorder(s, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
        if len(_fitted) > 400:
            _fitted.clear()
        _fitted[key] = (cv2.GaussianBlur(s, (0, 0), blur) if blur else s, sprite)
    return _fitted[key][0]


def put(frame, sprite, x, y, height, angle=0, turn=0, blur=0, shadow=None):
    """Draw a cut-out with its middle at x, y in pixels. angle spins it flat; turn (up to about 60) swings it
    round its upright axis; shadow is (across, down, softness, strength 0 to 1)."""
    s = _fit(sprite, height, blur)
    h, w = s.shape[:2]
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    ct, st = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    f = 3 * max(w, h)
    pts = []
    for px, py in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        z = f / (f + px * st)
        qx, qy = px * ct * z, py * z
        pts.append((x + qx * ca - qy * sa, y + qx * sa + qy * ca))
    pts = np.float32(pts)
    dx, dy, soft, strong = shadow or (0, 0, 0, 0)
    m = math.ceil(soft * 3)
    x0, y0 = np.floor(pts.min(0) + np.minimum((dx - m, dy - m), 0)).astype(int)
    x1, y1 = np.ceil(pts.max(0) + np.maximum((dx + m, dy + m), 0)).astype(int) + 1
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x0 >= x1 or y0 >= y1:
        return frame
    size = (int(x1 - x0), int(y1 - y0))
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), pts - np.float32((x0, y0)))
    roi = frame[y0:y1, x0:x1]
    if shadow:
        away = np.float32([[1, 0, dx], [0, 1, dy], [0, 0, 1]])
        dark = cv2.warpPerspective(s[..., 3], away @ M, size, flags=cv2.INTER_LINEAR)
        dark = cv2.GaussianBlur(dark, (0, 0), soft) if soft else dark
        keep = cv2.convertScaleAbs(dark, alpha=-strong, beta=255)
        roi[:] = cv2.multiply(roi, cv2.merge([keep] * 3), scale=1 / 255)
    layer = cv2.warpPerspective(s, M, size, flags=cv2.INTER_LINEAR)
    roi[:] = cv2.add(layer[..., :3], cv2.multiply(roi, cv2.merge([255 - layer[..., 3]] * 3), scale=1 / 255))
    return frame


SHADOW = (16, 22, 9, .34)


def ease(p):
    p = min(max(p, 0), 1)
    return p * p * p * (p * (6 * p - 15) + 10)


def beat(t, rest=.22, go=.18, hold=.36):
    """One action per loop: 0 at rest, moves to 1, holds, and returns. t runs from 0 to 1."""
    if t < rest:
        return 0.0
    if t < rest + go:
        return ease((t - rest) / go)
    if t < rest + go + hold:
        return 1.0
    return 1 - ease((t - rest - go - hold) / (1 - rest - go - hold))


# ---------- filming ----------
def render(name, draw, secs, fps=FPS, start=0.0, hard=False):
    """Film draw(t), t running from 0 to 1 once per loop. The film opens at `start`, which is also the still,
    so choose the moment that tells the story. hard=True for hard cuts, which have no join to check."""
    if secs > 8:
        raise SystemExit("Keep the loop to 8 seconds or less")
    OUT.mkdir(parents=True, exist_ok=True)
    n = round(secs * fps)
    frames = [draw((start + i / n) % 1).copy() for i in range(n)]
    mp4 = OUT / f"{name}.mp4"
    for crf in (20, 23, 26, 29, 32):
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                              "-r", str(fps), "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                              "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-colorspace", "bt709",
                              "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", str(mp4)],
                             stdin=subprocess.PIPE)
        for f in frames:
            p.stdin.write(f.tobytes())
        p.stdin.close()
        if p.wait():
            raise SystemExit("ffmpeg failed")
        if mp4.stat().st_size <= MAX_KB * 1024:
            break
    cv2.imwrite(str(OUT / f"{name}.jpg"), frames[0], [cv2.IMWRITE_JPEG_QUALITY, 84])
    cv2.imwrite(str(OUT / f"{name}-500.jpg"), cv2.resize(frames[0], (500, 281), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 80])

    small = [cv2.resize(f, (320, 180), interpolation=cv2.INTER_AREA) for f in frames]
    grid = [small[round(i * n / 12) % n] for i in range(12)]
    sheet = pathlib.Path(tempfile.gettempdir()) / f"{name}-sheet.jpg"
    cv2.imwrite(str(sheet), np.vstack([np.hstack(grid[r:r + 4]) for r in (0, 4, 8)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    stack = np.stack(small[::max(1, n // 40)]).astype(np.int16)
    moving = ((stack.max(0) - stack.min(0)).max(-1) > 8).mean() * 100
    step = [float(cv2.absdiff(small[i], small[i - 1]).mean()) for i in range(n)]
    join = "hard cuts" if hard else "loop joins cleanly" if step[0] <= max(step[1:]) * 1.5 + .05 else "THE LOOP JUMPS: fix the join"
    kb = mp4.stat().st_size // 1024
    print(f"{name}: {secs:g}s, {kb} KB{'' if kb <= MAX_KB else ' TOO BIG'}, {moving:.0f}% of the picture moves, {join}. Look at {sheet}")
    return str(sheet)


# ---------- recipes ----------
def split(name, sprite, back, lean=12, gap=105, height=430, secs=3.2, edge=5):
    """One action: an object is cut in two, the halves part, hold, and close again."""
    h, w = sprite.shape[:2]
    height = min(height, (SAFE - 2 * gap) * h / w)
    k = h / height
    nx, ny = math.cos(math.radians(lean)), math.sin(math.radians(lean))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    side = (xx - w / 2) * nx + (yy - h / 2) * ny
    halves = []
    for sign in (-1, 1):
        s = sprite.copy()
        d = side * sign
        s[..., :3] = np.where((d < edge * k)[..., None], np.uint8((226, 238, 244)), s[..., :3])  # the cut paper edge
        s[..., 3] = (s[..., 3] * (d / k + .5).clip(0, 1)).astype(np.uint8)
        halves.append((sign, s))
    paper = backdrop(back)

    def draw(t):
        p = beat(t)
        f = paper.copy()
        if p == 0:
            return put(f, sprite, W / 2, H / 2, height, shadow=SHADOW)
        for sign, s in halves:
            put(f, s, W / 2 + sign * nx * gap * p, H / 2 + sign * ny * gap * p, height, angle=sign * 4 * p, shadow=SHADOW)
        return f
    return render(name, draw, secs, start=.5)


def act(name, back, parts, secs=3.6, start=.5, timing=None):
    """One action in a still scene. parts are drawn in order; each is a dict with sprite, x, y, height and,
    if it moves, to={x, y, angle, turn, height}: where it goes at the top of the action. shadow is optional."""
    base = backdrop(back)

    def draw(t):
        p = beat(t, **(timing or {}))
        f = base.copy()
        for part in parts:
            at = {"angle": 0, "turn": 0, **{k: part[k] for k in ("x", "y", "height", "angle", "turn") if k in part}}
            to = part.get("to", {})
            at = {k: v + (to.get(k, v) - v) * p for k, v in at.items()}
            put(f, part["sprite"], blur=part.get("blur", 0), shadow=part.get("shadow", SHADOW), **at)
        return f
    return render(name, draw, secs, start=start)


def tumble(name, hero, back, bits=(), secs=5.0, turns=1, height=420, count=18, near=3, seed=3, start=0.0):
    """A product turning over in mid-air while small pieces (bits: a list of cut-outs) fall past it,
    the far ones small and sharp, the near ones large and out of focus."""
    rng = np.random.default_rng(seed)
    base = backdrop(back)
    cloud = []
    for i in range(count if len(bits) else 0):
        close = i < near
        size = rng.uniform(150, 230) if close else rng.uniform(34, 92)
        cloud.append(dict(s=bits[i % len(bits)], close=close, size=size, blur=rng.uniform(8, 13) if close else max(0, 2.4 - size / 34),
                          x=(i + rng.uniform(.1, .9)) / near * W if close else ((i * .618) % 1) * W, y=rng.uniform(0, 1), laps=2 if close else 1,
                          spin=rng.choice((-2, -1, 1, 2)), a=rng.uniform(0, 360), f=rng.uniform(0, 1)))

    def draw(t):
        f = base.copy()
        for layer in (False, True):
            for c in (c for c in cloud if c["close"] == layer):
                m = c["size"] + 60
                put(f, c["s"], c["x"] + 14 * math.sin(TAU * (t + c["f"])), (c["y"] + c["laps"] * t) % 1 * (H + 2 * m) - m, c["size"],
                    angle=c["a"] + 360 * c["spin"] * t, turn=48 * math.sin(TAU * (t + c["f"])), blur=c["blur"])
            if not layer:
                put(f, hero, W / 2 + 10 * math.sin(TAU * t), H / 2 + 14 * math.cos(TAU * t), height,
                    angle=-14 + 360 * turns * t, turn=26 * math.sin(TAU * t))
        return f
    return render(name, draw, secs, start=start)


def swap(name, sprites, back, hold=.5, height=430):
    """One object replaced by the next in the same spot, on hard cuts. back: one colour, or a list to change with them."""
    if hold < .4:
        raise SystemExit("hold must be at least 0.4: faster cuts can harm people with photosensitive epilepsy")
    backs = back if isinstance(back, (list, tuple)) else [back]
    shots = []
    for i, s in enumerate(sprites):
        h, w = s.shape[:2]
        size = min(height, 760 * h / w)
        shots.append(put(backdrop(backs[i % len(backs)]).copy(), s, W / 2, H / 2, size, angle=(-2, 2, -1, 1)[i % 4], shadow=SHADOW))
    n = len(shots)
    return render(name, lambda t: shots[min(int(t * n + 1e-6), n - 1)], n * hold, fps=10, hard=True)


def cuts(name, photos, hold=1.2):
    """Three to six full-frame photos on hard cuts. Each is a path, or (path, focus, zoom) as for cover()."""
    if not 3 <= len(photos) <= 6:
        raise SystemExit("Use three to six photos")
    shots = [cover(*p) if isinstance(p, tuple) else cover(p) for p in photos]
    n = len(shots)
    return render(name, lambda t: shots[min(int(t * n + 1e-6), n - 1)], n * hold, fps=10, hard=True)


def flow(name, photo, area, drift, secs=5.0, focus=(.5, .5), zoom=1.0, feather=12, ripple=12):
    """A still photo in which only smoke, steam, cloud or water moves. area: one or more outlines, each a list of
    (across, down) points from 0 to 1 in the finished frame, kept just inside the thing that moves. drift: how far
    it travels, (across, down) in pixels a loop: about 100 for smoke and steam, 30 to 60 for water and cloud."""
    im = cover(photo, focus, zoom)
    mask = np.zeros((H, W), np.uint8)
    shapes = area if isinstance(area[0][0], (list, tuple)) else [area]
    cv2.fillPoly(mask, [np.int32([(x * W, y * H) for x, y in s]) for s in shapes], 1)
    soft = cv2.GaussianBlur(cv2.erode(mask * 255, np.ones((feather, feather), np.uint8), borderValue=255), (0, 0), feather / 2)
    soft = cv2.merge([soft.astype(np.float32) / 255] * 3)
    # outside the area, mirror what is well inside it, so that nothing still is dragged along at the edges
    yy, xx = np.mgrid[0:H, 0:W]
    mask = cv2.erode(mask, np.ones((17, 17), np.uint8), borderValue=1)
    if not mask.any():
        raise SystemExit("That area is too small to animate")
    _, lab = cv2.distanceTransformWithLabels(1 - mask, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    edge = np.zeros((lab.max() + 1, 2), np.int32)
    edge[lab[mask == 1]] = np.stack([yy[mask == 1], xx[mask == 1]], 1)
    ey, ex = edge[lab][..., 0], edge[lab][..., 1]
    my, mx = (2 * ey - yy).clip(0, H - 1), (2 * ex - xx).clip(0, W - 1)
    ok = mask[my, mx] == 1
    mirrored = im[np.where(ok, my, ey), np.where(ok, mx, ex)]
    rng = np.random.default_rng(5)
    noise = [cv2.GaussianBlur(rng.normal(0, 1, (H // 8, W // 8)).astype(np.float32), (0, 0), 6) for _ in (0, 1)]
    fx, fy = (cv2.resize(v / v.std() * ripple, (W, H), interpolation=cv2.INTER_CUBIC) + d for v, d in zip(noise, drift))
    xx, yy = xx.astype(np.float32), yy.astype(np.float32)

    def draw(t):
        a, b = t % 1, (t + .5) % 1
        one, two = (cv2.remap(mirrored, xx - fx * (p - .5), yy - fy * (p - .5), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT) for p in (a, b))
        moving = cv2.addWeighted(one, 1 - abs(2 * a - 1), two, 1 - abs(2 * b - 1), 0).astype(np.float32)
        return (im + (moving - im) * soft).round().clip(0, 255).astype(np.uint8)
    return render(name, draw, secs)
