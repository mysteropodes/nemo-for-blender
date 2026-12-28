"""Dessine les icônes de la barre d'outils : Blender -b --factory-startup --python icones.py. Grille de 24, y vers le bas."""
import math, os
import bpy, numpy as np
OUT, N, SS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nemo_kit", "icons"), 64, 3
W = 1.7
Y, X = np.mgrid[0:N * SS, 0:N * SS]
P = np.stack(((X + .5) * 24 / (N * SS), (Y + .5) * 24 / (N * SS)), -1)


def seg(a, b, w):
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    t = np.clip(((P - a) @ d) / max(d @ d, 1e-9), 0, 1)
    return np.linalg.norm(P - a - t[..., None] * d, axis=-1) <= w / 2


def line(*pts, w=W, close=False):
    pts = list(pts) + ([pts[0]] if close else [])
    return np.any([seg(a, b, w) for a, b in zip(pts, pts[1:])], axis=0)


def fill(*pts):
    r = np.zeros(X.shape, bool)
    x, y = P[..., 0], P[..., 1]
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        if ay != by:
            r ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return r


def arc(cx, cy, rx, ry=None, a=0, b=360, n=40):
    ry = ry or rx
    return [(cx + rx * math.cos(math.radians(a + (b - a) * i / n)), cy + ry * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]


def dash(pts, on=2.2, off=1.7, w=W):
    out, run, draw = [], 0, True
    for a, b in zip(pts, pts[1:]):
        L, p = math.dist(a, b), 0
        while p < L:
            q = min(L, p + (on if draw else off) - run)
            if draw:
                out.append(seg([a[i] + (b[i] - a[i]) * p / L for i in (0, 1)], [a[i] + (b[i] - a[i]) * q / L for i in (0, 1)], w))
            run += q - p
            p = q
            if run >= (on if draw else off) - 1e-6:
                run, draw = 0, not draw
    return np.any(out, axis=0)


def head(x, y, d, s=3.0):
    """Pointe de flèche, d en degrés"""
    c = lambda a, r: (x + r * math.cos(math.radians(d + a)), y + r * math.sin(math.radians(d + a)))
    return fill(c(0, s), c(125, s * .95), c(-125, s * .95))


sq = lambda a, b: [(a, a), (b, a), (b, b), (a, b), (a, a)]
star = [(12 + (9 if i % 2 == 0 else 3.9) * math.sin(math.pi * i / 5), 12.8 - (9 if i % 2 == 0 else 3.9) * math.cos(math.pi * i / 5)) for i in range(10)]
rot = lambda pts, a, c=(12, 12): [(c[0] + (x - c[0]) * math.cos(a) - (y - c[1]) * math.sin(a), c[1] + (x - c[0]) * math.sin(a) + (y - c[1]) * math.cos(a)) for x, y in pts]
A = math.radians(45)
I = {
    "SELECT": fill((6, 2), (6, 19.5), (10.2, 15.8), (13, 21.8), (15.6, 20.6), (12.8, 14.8), (18.4, 14.4)),
    "HAND": line((8.2, 12), (8.2, 5.6), w=2.3) | line((11.2, 11), (11.2, 3.6), w=2.3) | line((14.2, 11), (14.2, 4.2), w=2.3) | line((17.2, 12), (17.2, 6.8), w=2.3) | line((4.4, 12.6), (8, 17), w=2.4) | fill((7.1, 10), (18.35, 10), (18.35, 15.5), (15.6, 21), (10.4, 21), (6.8, 16.6)),
    "ZOOM": line(*arc(10, 10, 6)) | line((14.8, 14.8), (20.2, 20.2), w=3),
    "ORBIT": line(*arc(12, 12, 9.2, 4.2, 25, 325), w=1.6) | head(19.4, 9.2, 60, 2.8) | fill(*arc(12, 12, 3.1)),
    "PAN": line((12, 5), (12, 19)) | line((5, 12), (19, 12)) | head(12, 5, -90) | head(12, 19, 90) | head(5, 12, 180) | head(19, 12, 0),
    "DOLLY": line((12, 6), (12, 17)) | head(12, 5.4, -90, 3.4) | head(12, 17.6, 90, 3.4) | line((5, 21), (8.4, 12.5), w=1.3) | line((19, 21), (15.6, 12.5), w=1.3),
    "ROTATE": line(*arc(12, 12.5, 7.6, None, -150, 150)) | head(5.6, 8.2, 130, 3.8),
    "ANCHOR": dash(sq(3.6, 20.4)) | line(*arc(12, 12, 2.6), w=1.4) | line((12, 7), (12, 17), w=1.2) | line((7, 12), (17, 12), w=1.2),
    "RECT": line((4, 5.5), (20, 5.5), (20, 18.5), (4, 18.5), close=True), "ROUND": line(*(arc(8.5, 9.5, 4, None, 180, 270, 8) + arc(15.5, 9.5, 4, None, 270, 360, 8) + arc(15.5, 14.5, 4, None, 0, 90, 8) + arc(8.5, 14.5, 4, None, 90, 180, 8)), close=True),
    "ELLIPSE": line(*arc(12, 12, 8.2)), "POLYGON": line(*arc(12, 12, 8.8, None, -90, 270, 6)), "STAR": line(*star, close=True),
    "CUBE": line((12, 3), (19.8, 7.4), (19.8, 16.6), (12, 21), (4.2, 16.6), (4.2, 7.4), close=True) | line((4.2, 7.4), (12, 11.8), (19.8, 7.4)) | line((12, 11.8), (12, 21)),
    "SPHERE": line(*arc(12, 12, 8.6)) | line(*arc(12, 12, 8.6, 3.2, 0, 180), w=1.3) | line(*arc(12, 12, 3.2, 8.6, 90, 270), w=1.3),
    "CYLINDER": line(*arc(12, 6, 6.8, 2.6)) | line((5.2, 6), (5.2, 18)) | line((18.8, 6), (18.8, 18)) | line(*arc(12, 18, 6.8, 2.6, 0, 180)),
    "CONE": line((12, 3), (4.8, 18)) | line((12, 3), (19.2, 18)) | line(*arc(12, 18, 7.2, 2.6)), "PLANE": line((7, 6), (22, 6), (17, 18), (2, 18), close=True),
    "PEN": (fill((12, 2.2), (17.4, 11.5), (15, 17), (9, 17), (6.6, 11.5)) & ~line((12, 3), (12, 11.6), w=1.3) & ~fill(*arc(12, 12, 1.7))) | fill((8.6, 18.4), (15.4, 18.4), (15.4, 21.6), (8.6, 21.6)),
    "TEXT": line((5, 4.6), (19, 4.6), w=2.4) | line((12, 4.6), (12, 20), w=2.4) | line((5, 4.6), (5, 7.4)) | line((19, 4.6), (19, 7.4)) | line((9.4, 20), (14.6, 20)),
    "BRUSH": line((20.4, 3.4), (12.4, 12.2), w=3.2) | fill((8.6, 12), (12.6, 15.8), (11.6, 19), (8.6, 21), (3, 21), (5, 18.6), (5.6, 14.6)),
    "STAMP": fill(*arc(12, 5.6, 3.5)) | fill((10.6, 7), (13.4, 7), (14.2, 13.4), (9.8, 13.4)) | fill((4.6, 13), (19.4, 13), (19.4, 17.4), (4.6, 17.4)) | line((4.6, 20.4), (19.4, 20.4)),
    "ERASER": (fill(*rot([(2.6, 8), (21.4, 8), (21.4, 16), (2.6, 16)], -A)) & ~line(*rot([(10, 7), (10, 17)], -A), w=1.4)),
    "POINTS": line(*[(2.6 + 18.8 * i / 30, 16.5 - 11 * math.exp(-((i / 30 - .5) / .19) ** 2)) for i in range(31)], w=1.7) | fill((9.6, 3.1), (14.4, 3.1), (14.4, 7.9), (9.6, 7.9)) | (fill(*arc(2.9, 16.5, 2.2)) | fill(*arc(21.1, 16.5, 2.2))),
    "SHAPPER": line((5, 18.6), (12.4, 11), w=1.6) | line((12.4, 11), (18.6, 5.2), w=1.6) | fill(*arc(5, 18.8, 3)) | (fill(*arc(12.4, 11, 3.4)) & ~fill(*arc(12.4, 11, 1.5))) | (fill(*arc(18.9, 5, 3.4)) & ~fill(*arc(18.9, 5, 1.5))) | line(*arc(9, 8, 7.4, a=172, b=262), w=1.4),
    "ROTO": dash(sq(2.8, 19.2), 1.9, 1.7, 1.5) | fill(*arc(11, 8.2, 2.7)) | fill((6.6, 17), (7.4, 12.6), (14.6, 12.6), (15.4, 17)) | (line((21.4, 12.8), (16.6, 19), w=2.4) | fill((14.6, 18), (17.8, 20.4), (16, 22.4), (12.8, 22.4))),
    "PUPPET": fill(*rot([(8, 2.4), (16, 2.4), (15, 5), (15, 9.6), (18.4, 13.6), (5.6, 13.6), (9, 9.6), (9, 5)], A)) | line(*rot([(12, 13), (12, 21.6)], A), w=1.6)}
chk = np.any([fill((3 + 4.5 * i, 3 + 4.5 * j), (7.5 + 4.5 * i, 3 + 4.5 * j), (7.5 + 4.5 * i, 7.5 + 4.5 * j), (3 + 4.5 * i, 7.5 + 4.5 * j)) for i in range(4) for j in range(4) if (i + j) % 2 == 0], axis=0)
I.update({
    "G_LINE": line((4.5, 19.5), (19.5, 4.5), w=2),
    "STROKES": line((6, 3), (6, 19.5), (10.4, 15.6), (13.2, 21), (15.6, 19.8), (12.9, 14.6), (18.6, 14.2), close=True),
    "BUCKET": line((4, 12.5), (11.5, 5), (18.5, 12), (11, 19.5), close=True) | fill((5, 12.7), (17.5, 12.7), (11, 19)) | line((11.5, 5), (8.6, 2.4)) | fill((20.4, 13.6), (22.4, 17.4), (22, 19.6), (20.4, 20.4), (18.8, 19.6), (18.4, 17.4)),
    "V_FAST": line((3, 5), (21, 5), (21, 19), (3, 19), close=True) | fill((13.4, 6.8), (8.2, 12.8), (11.6, 12.8), (10.4, 17.2), (15.8, 11), (12.4, 11)),
    "V_ALPHA": chk | line((3, 3), (21, 3), (21, 21), (3, 21), close=True, w=1.2),
    "V_PATH": line((5, 18.5), (7.5, 6.5), (15, 4.5), (19, 18.5), close=True) | np.any([fill((x - 2, y - 2), (x + 2, y - 2), (x + 2, y + 2), (x - 2, y + 2)) for x, y in ((5, 18.5), (7.5, 6.5), (15, 4.5), (19, 18.5))], axis=0),
    "V_ROI": line((3, 5), (21, 5), (21, 19), (3, 19), close=True) | fill((8, 9), (16, 9), (16, 15), (8, 15)),
    "V_GUIDES": line((3.5, 5.5), (20.5, 5.5), (20.5, 18.5), (3.5, 18.5), close=True) | line((12, 2.5), (12, 8.5), w=1.4) | line((12, 15.5), (12, 21.5), w=1.4) | line((1.5, 12), (7.5, 12), w=1.4) | line((16.5, 12), (22.5, 12), w=1.4),
    "V_EXPO": line(*arc(12, 12, 9)) | np.any([line((12 + 9 * math.cos(math.radians(k)), 12 + 9 * math.sin(math.radians(k))), (12 + 4 * math.cos(math.radians(k + 75)), 12 + 4 * math.sin(math.radians(k + 75))), w=1.5) for k in range(0, 360, 60)], axis=0),
    "V_SHOT": (fill((2.5, 7), (7.5, 7), (9.2, 4), (14.8, 4), (16.5, 7), (21.5, 7), (21.5, 20), (2.5, 20)) & ~fill(*arc(12, 13, 4.6))) | fill(*arc(12, 13, 2.8)),
    "V_SEE": line(*arc(12, 15.5, 9.5, 8, 205, 335)) | line(*arc(12, 8.5, 9.5, 8, 25, 155)) | fill(*arc(12, 12, 3.1)),
    "V_FLIP": dash([(12, 2.5), (12, 21.5)], 2.2, 2) | line((8.5, 6), (8.5, 18), (2, 18), close=True) | fill((15.5, 6), (22, 18), (15.5, 18)),
    "TURN": line(*rot([(5.5, 7.5), (18.5, 7.5), (18.5, 16.5), (5.5, 16.5)], math.radians(-24), (12, 13.2)), close=True) | line(*arc(12, 12.5, 10.2, 10.2, 232, 292), w=1.5) | head(17.6, 4.1, 32, 3.1),
    "V_WIDE": line((3, 3), (14, 3), (14, 14), (3, 14), close=True) | dash([(17, 9), (21, 9), (21, 21), (9, 21), (9, 17)], 2, 1.8)})
ez = lambda f, n=24: [(5 + 14 * i / n, 19 - 14 * f(i / n)) for i in range(n + 1)]
I.update({
    "K_LEFT": line((5, 3.5), (5, 20.5)) | line((5, 7), (15, 7)) | line((5, 12), (11, 12)) | line((5, 17), (19, 17)),
    "K_CENTER": line((12, 3.5), (12, 20.5)) | line((6.5, 7), (17.5, 7)) | line((8.8, 12), (15.2, 12)) | line((4.5, 17), (19.5, 17)),
    "K_RIGHT": line((19, 3.5), (19, 20.5)) | line((9, 7), (19, 7)) | line((13, 12), (19, 12)) | line((5, 17), (19, 17)),
    "K_HERE": line((12, 5), (12, 21)) | fill((8, 2), (16, 2), (16, 4.4), (12, 8.6), (8, 4.4)) | fill((12, 11.4), (15.8, 15.2), (12, 19), (8.2, 15.2)) | line((2.4, 15.2), (5.6, 15.2)) | line((18.4, 15.2), (21.6, 15.2)),
    "K_EXIT": line((3, 18), (8.5, 7), (15.5, 7), (19, 14)) | head(20, 16.4, 63, 3.4) | fill(*arc(3.6, 17.4, 2)),
    "K_WAVE": line((3, 5), (11, 5)) | line((6, 12), (14, 12)) | line((11, 19), (19, 19)) | fill(*arc(12.4, 5, 2.3)) | fill(*arc(15.4, 12, 2.3)) | fill(*arc(20, 19, 2.3)),
    "K_PASTE": line((5, 5), (5, 21), (19, 21), (19, 5), close=True) | fill((8.6, 2.6), (15.4, 2.6), (15.4, 7.2), (8.6, 7.2)) | line((8, 17.6), (10.6, 17), (13.4, 11.4), (16, 10.8)),
    "K_FLIP": line((5, 7.5), (16.6, 7.5)) | head(17.8, 7.5, 0, 3.4) | line((19, 16.5), (7.4, 16.5)) | head(6.2, 16.5, 180, 3.4),
    "K_HOLD": line((4, 19), (12, 19), (12, 5), (20, 5)),
    "K_LINEAR": line((5, 19), (19, 5)) | fill((5, 16.4), (7.6, 19), (5, 21.6), (2.4, 19)) | fill((19, 2.4), (21.6, 5), (19, 7.6), (16.4, 5)),
    "K_AUTO": line(*ez(lambda t: .4 * t + .3 * (1 - math.cos(math.pi * t)))),
    "K_EASE": line(*ez(lambda t: t * t * t * (t * (6 * t - 15) + 10))) | fill(*arc(5, 19, 2.1)) | fill(*arc(19, 5, 2.1)),
    "K_IN": line(*ez(lambda t: 1 - (1 - t) ** 2.6)) | fill(*arc(19, 5, 2.1)),
    "K_OUT": line(*ez(lambda t: t ** 2.6)) | fill(*arc(5, 19, 2.1)),
    "K_SPLIT": line((4, 20), (4, 8)) | line((4, 20), (16, 20)) | head(4, 6.6, -90, 3.2) | head(17.4, 20, 0, 3.2) | line((8.5, 15.5), (19, 5), w=1.4)})
GROUPS = ("RECT", "ROUND", "ELLIPSE", "POLYGON", "STAR", "CUBE", "SPHERE", "CYLINDER", "CONE", "PLANE")
os.makedirs(OUT, exist_ok=True)


def save(name, mask, tint=None):
    a = mask.reshape(N, SS, N, SS).mean((1, 3)).astype(np.float32)
    px = np.full((N, N, 4), .86, np.float32)
    if tint is not None:
        px[..., :3] = tint.reshape(N, SS, N, SS, 3).max((1, 3))
    px[..., 3] = a
    im = bpy.data.images.new(name, N, N, alpha=True)
    im.pixels.foreach_set(px[::-1].ravel())
    im.filepath_raw, im.file_format = f"{OUT}/{name}.png", "PNG"
    im.save()


for k, m in I.items():
    save(k.lower(), m)
    if k in GROUPS:                                     # avec le petit coin d'After : l'outil en cache d'autres
        s = np.zeros_like(m)
        n = N * SS
        q = (np.arange(n) * 24 // n)
        ix = np.clip(((np.arange(n) + .5) / .86).astype(int), 0, n - 1)
        inside = (np.arange(n) + .5) / .86 < n
        s = m[np.ix_(ix, ix)] & np.outer(inside, inside)
        save(k.lower() + "_menu", s | fill((23.5, 18), (23.5, 23.5), (18, 23.5)))
far, near = [(9.5 + 1.67 * i, 6.5) for i in range(4)], [(1.5 + 7 * i, 19) for i in range(4)]
save("v_floor", np.any([line(a, b, w=1.35) for a, b in zip(far, near)] + [line((9.5 - 8 * q, 6.5 + 12.5 * q), (14.5 + 8 * q, 6.5 + 12.5 * q), w=1.35) for q in (0, .32, 1)], axis=0))      # sol en perspective
discs = [fill(*arc(x, y, 6)) for x, y in ((12, 8), (7.8, 15), (16.2, 15))]
rgb = np.stack(discs, -1).astype(np.float32) * .95
save("v_rgb", np.any(discs, axis=0), rgb)
for k, n in enumerate("rgb"):
    save("v_" + n, discs[0] | fill(*arc(12, 12, 7.5)), np.full(rgb.shape, .25, np.float32) + np.eye(3, dtype=np.float32)[k] * .7)
save("a_dot", fill(*arc(12, 12, 3)))                             # grille du point d'ancrage
save("a_mid", line((12, 7), (12, 17)) | line((7, 12), (17, 12)))
on = fill(*arc(12, 12, 4.4))
save("a_on", on | (fill(*arc(12, 12, 9.5)) & ~fill(*arc(12, 12, 7.6))), np.broadcast_to(np.array((.3, .5, 1), np.float32), (*X.shape, 3)).copy())
bar = lambda x, y, w, h: fill((x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2))
turn = lambda m: m.T                                     # la même icône, couchée
al = {"l": line((3.5, 3), (3.5, 21)) | bar(10, 8, 9, 4.6) | bar(12.5, 16, 14, 4.6), "cx": line((12, 3), (12, 21), w=1.4) | bar(12, 8, 10, 4.6) | bar(12, 16, 17, 4.6), "r": line((20.5, 3), (20.5, 21)) | bar(14, 8, 9, 4.6) | bar(11.5, 16, 14, 4.6)}
di = {"l": line((3.5, 3), (3.5, 21), w=1.4) | line((14, 3), (14, 21), w=1.4) | bar(6.2, 12, 4.6, 11) | bar(16.7, 12, 4.6, 7), "cx": line((6.5, 3), (6.5, 21), w=1.4) | line((17.5, 3), (17.5, 21), w=1.4) | bar(6.5, 12, 5.6, 11) | bar(17.5, 12, 5.6, 7),
      "r": line((10, 3), (10, 21), w=1.4) | line((20.5, 3), (20.5, 21), w=1.4) | bar(7.3, 12, 4.6, 11) | bar(17.8, 12, 4.6, 7)}
for n, D in (("al_", al), ("di_", di)):                  # panneau Aligner : aligner, distribuer
    for a, b in (("l", "t"), ("cx", "cy"), ("r", "b")):
        save(n + a, D[a])
        save(n + b, turn(D[a]))
sheet = np.concatenate([np.concatenate([v for v in list(I.values())[i:i + 9]] + [np.zeros_like(X, bool)] * (9 - len(list(I.values())[i:i + 9])), 1) for i in range(0, len(I), 9)], 0)
h, w = sheet.shape
im = bpy.data.images.new("planche", w, h)
px = np.ones((h, w, 4), np.float32)
px[..., :3] = np.where(sheet[..., None], .86, .12)
im.pixels.foreach_set(px[::-1].ravel())
im.filepath_raw, im.file_format = os.environ.get("PLANCHE", "/tmp/planche.png"), "PNG"
im.save()
