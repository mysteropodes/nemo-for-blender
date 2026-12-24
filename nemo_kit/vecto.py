"""D'une image à des tracés : quelques couleurs, des zones nettes, puis le contour de chacune, suivi par l'outil de Blender (Grease Pencil).
Les zones se glissent un peu sous leurs voisines : aucun filet ne se voit entre deux calques, et chacune garde sa vraie forme."""
import bpy
import numpy as np
from .comp import drop_scene
from .shapes2d import Doc, Group, Shape, flatten, shoelace, winding
from .svg_trace import _cubic, _unit

SMALL, BIG = 1100, 2400                                 # en dessous on double l'image, au-dessus on la réduit
MOST = 400                                              # formes, une par calque
HEAVY = 6000                                            # points d'une couleur au-delà desquels on garde le contour tel quel


# ---------------------------------------------------------------- lire
def pixels(img):
    """(hauteur, largeur, 4), la première ligne en haut, couleurs telles qu'on les voit"""
    w, h = img.size
    if not w or not h:
        raise ValueError(f"Image illisible : {img.name}")
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1].copy()
    if img.is_float:
        a[..., :3] = np.stack(to_srgb_all(a[..., :3]), -1)
    return np.clip(np.nan_to_num(a), 0, 1)


def to_srgb_all(c):
    c = np.maximum(c, 0)
    return [np.where(v <= .0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - .055) for v in np.moveaxis(c, -1, 0)]


def sized(a):
    """L'image à une taille où les contours sont fins sans être longs à suivre → (image, facteur)"""
    h, w = a.shape[:2]
    if max(h, w) > BIG:
        k = -(-max(h, w) // BIG)
        b = a[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k, 4)
        return b.mean((1, 3)), 1 / k
    if max(h, w) > SMALL:
        return a, 1.0
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), "edge")
    out = np.empty((h * 2, w * 2, 4), np.float32)
    for y in (0, 1):
        for x in (0, 1):
            r, c = slice(2 * y, 2 * y + h), slice(2 * x, 2 * x + w)
            m, n = p[1:-1, 1:-1], p[r, 1:-1]
            out[y::2, x::2] = m * .5625 + n * .1875 + p[1:-1, c] * .1875 + p[r, c] * .0625
    return out, 2.0


# ---------------------------------------------------------------- choisir les couleurs
def lab(c):
    """Couleurs vues → un espace où les écarts sont ceux de l'œil (Oklab)"""
    c = np.asarray(c, np.float32)
    v = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    m = v @ np.array([[.4122, .2119, .0883], [.5363, .6807, .2817], [.0515, .1074, .63]], np.float32)
    return np.cbrt(m) @ np.array([[.2105, 1.978, .0259], [.7936, -2.4286, .7828], [-.0041, .4506, -.8087]], np.float32)


def calm(a):
    """Les pixels d'un aplat, loin des bords adoucis"""
    e = np.zeros(a.shape[:2], np.float32)
    dy, dx = np.abs(np.diff(a, axis=0)).max(-1), np.abs(np.diff(a, axis=1)).max(-1)
    e[1:] = dy
    e[:-1] = np.maximum(e[:-1], dy)
    e[:, 1:] = np.maximum(e[:, 1:], dx)
    e[:, :-1] = np.maximum(e[:, :-1], dx)
    return e < .05


def settled(P, W, C):
    """Chaque teinte se place au milieu de celles qu'elle représente → (teintes, poids, groupe de chaque point)"""
    for _ in range(24):
        near = ((P[:, None] - C[None]) ** 2).sum(-1).argmin(1)
        w = np.bincount(near, W, len(C))
        new = np.stack([np.bincount(near, W * P[:, i], len(C)) for i in range(3)], -1) / np.maximum(w, 1e-9)[:, None]
        new = np.where(w[:, None] > 0, new, C)
        done, C = np.abs(new - C).max() < 1e-4, new
        if done:
            break
    return C, w, near


def palette(a, seen, many):
    """Les couleurs qui résument l'image, dans l'espace de l'œil"""
    q = seen & calm(a)
    if q.sum() < .7 * seen.sum():                       # une photo, ou une matière : tout compte
        q = seen
    c = a[q][:, :3]
    key = (c * 31.99).astype(np.int32) @ np.array([1024, 32, 1])
    _k, where, n = np.unique(key, return_inverse=True, return_counts=True)
    mean = np.stack([np.bincount(where.ravel(), c[:, i]) / n for i in range(3)], -1)
    P, W = lab(mean), n.astype(np.float64)
    C = [P[W.argmax()]]
    far = ((P - C[0]) ** 2).sum(-1)
    while len(C) < min(many, len(P)) and far.max() > 1e-4:
        C.append(P[(far * W ** .5).argmax()])
        far = np.minimum(far, ((P - C[-1]) ** 2).sum(-1))
    C, w, near = settled(P, W, np.array(C))
    for _ in range(len(C)):                             # deux teintes jumelles en font une seule, la place libre va au groupe le plus mélangé
        d = ((C[:, None] - C[None]) ** 2).sum(-1) * (w[:, None] * w[None] / np.maximum(w[:, None] + w[None], 1e-9))
        d[np.diag_indices(len(C))] = np.inf
        spread = np.bincount(near, W * ((P - C[near]) ** 2).sum(-1), len(C))
        (i, j), k = np.unravel_index(d.argmin(), d.shape), int(spread.argmax())
        if k in (i, j) or d[i, j] > .3 * spread[k]:
            break
        q = P[near == k] - C[k]
        axis = np.linalg.eigh((q * W[near == k][:, None]).T @ q)[1][:, -1] * (spread[k] / w[k]) ** .5
        C[j] = (C[i] * w[i] + C[j] * w[j]) / (w[i] + w[j])
        C[i], C[k] = C[k] + axis, C[k] - axis
        C, w, near = settled(P, W, C)
    keep = []
    for i in np.argsort(-w):
        if w[i] and all(((C[i] - C[j]) ** 2).sum() > .03 ** 2 for j in keep):
            keep.append(i)
    return C[keep]


def nearest(a, C):
    out = np.empty(a.shape[:2], np.int16)
    for y in range(0, len(a), 256):
        out[y:y + 256] = ((lab(a[y:y + 256, :, :3])[..., None, :] - C) ** 2).sum(-1).argmin(-1)
    return out


# ---------------------------------------------------------------- des zones propres
def shift(a, y, x):
    """L'image glissée d'un pixel, le bord répété"""
    h, w = a.shape
    return a[np.clip(np.arange(h) + y, 0, h - 1)][:, np.clip(np.arange(w) + x, 0, w - 1)]


AROUND = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if y or x]


def parts(L):
    """Zones d'un seul tenant → (numéro de zone par pixel, surface de chacune)"""
    h, w = L.shape
    start = np.ones((h, w), bool)
    start[:, 1:] = L[:, 1:] != L[:, :-1]
    run = start.ravel().cumsum().reshape(h, w) - 1
    up = np.arange(run[-1, -1] + 1)
    same = L[1:] == L[:-1]
    e = np.unique(run[:-1][same].astype(np.int64) * len(up) + run[1:][same])
    a, b = e // len(up), e % len(up)
    while True:
        p, q = up[a], up[b]
        m = p != q
        if not m.any():
            break
        np.minimum.at(up, np.maximum(p, q)[m], np.minimum(p, q)[m])
        while (up[up] != up).any():
            up = up[up]
    _u, n = np.unique(up, return_inverse=True)
    out = n[run]
    return out, np.bincount(out.ravel())


def filled(L, lost):
    """Les pixels perdus prennent la zone d'à côté"""
    L = np.where(lost, -9, L)
    for _ in range(400):
        gap = L == -9
        if not gap.any() or gap.all():
            break
        for y, x in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            L = np.where(L == -9, shift(L, y, x), L)
    return L


def tidy(L, a, least):
    """Enlève les filets d'un bord adouci (une teinte mélangée, coincée entre deux autres), puis les taches trop petites"""
    core = np.ones(L.shape, bool)
    for y, x in AROUND:
        core &= shift(L, y, x) == L
    kept = core.copy()
    for y, x in AROUND:
        kept |= shift(core, y, x) & (shift(L, y, x) == L)
    lum = a[..., :3] @ np.array([.3, .59, .11], np.float32)
    lo = hi = lum
    for _ in range(2):
        for y, x in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            lo, hi = np.minimum(lo, shift(lo, y, x)), np.maximum(hi, shift(hi, y, x))
    L = filled(L, ~kept & (lum > lo + .04) & (lum < hi - .04))
    if least > 0:
        zone, size = parts(L)
        small = size < least
        if small.any() and not small.all():
            L = filled(L, small[zone])
    return L


# ---------------------------------------------------------------- suivre les contours
class Tracer:
    """L'outil de Blender qui suit une image, dans une scène à part"""

    def __enter__(self):
        self.kept = {k: set(getattr(bpy.data, k)) for k in ("objects", "grease_pencils", "materials", "images")}
        self.scene = bpy.data.scenes.new("Tracé d'image")
        self.o = bpy.data.objects.new("Tracé d'image", None)
        self.o.empty_display_type = "IMAGE"
        self.scene.collection.objects.link(self.o)
        self.scene.view_layers[0].objects.active = self.o
        return self

    def __exit__(self, *_a):
        drop_scene(self.scene)
        for k, old in self.kept.items():
            data = getattr(bpy.data, k)
            for x in [x for x in data if x not in old]:
                data.remove(x)

    def __call__(self, mask, k):
        """Masque (première ligne en haut) → tracés fermés, en pixels de l'image d'origine"""
        h, w = mask.shape
        m = np.pad(mask, 2)                             # une forme qui touche le bord garde son contour
        H, W = m.shape
        img = bpy.data.images.new("Tracé d'image", W, H)
        a = np.ones((H, W, 4), np.float32)
        a[..., :3] = ~m[::-1, :, None]
        img.pixels.foreach_set(a.ravel())
        img.pack()                                      # sans fichier ni contenu rangé, Blender refuse de la suivre
        self.o.data = img
        had, s = set(self.scene.objects), self.scene
        with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0], collection=s.collection, active_object=self.o, object=self.o, selected_objects=[self.o]):
            bpy.ops.grease_pencil.trace_image("EXEC_DEFAULT", target="NEW", threshold=.5)
        out = []
        for g in set(s.objects) - had:
            out += [q for la in g.data.layers for f in la.frames for q in self.loops(f.drawing, W, H)]
        self.o.data = None
        bpy.data.images.remove(img)
        lim, light = np.array([w, h] * 3, np.float64), sum(map(len, out)) < HEAVY
        return [(True, (lean(np.clip((smooth(q, .2 + .25 * k) if light else q) - 2, 0, lim)) / k).tolist()) for q in out]

    @staticmethod
    def loops(d, W, H):
        n = len(d.attributes["position"].data) if "position" in d.attributes else 0
        if not n:
            return
        T, big = [], max(W, H)
        for name in ("position", "handle_left", "handle_right"):
            v = np.empty(n * 3, np.float32)
            d.attributes[name].data.foreach_get("vector", v)
            v = v.reshape(n, 3)
            T += [v[:, 0] * big + W / 2 - .5, H / 2 + .5 - v[:, 1] * big]
        P = np.stack(T, -1).astype(np.float64)
        at = [o.value for o in d.curve_offsets]
        for a, b in zip(at, at[1:]):
            if b - a > 1:
                yield P[a:b]


def corners(P):
    """Rangs des vrais angles : la direction change d'un coup, vue à trois pixels de part et d'autre"""
    n, L = len(P), np.hypot(*(np.roll(P, -1, 0) - P).T)
    at = np.concatenate(([0.0], np.cumsum(L)))
    total = at[-1]
    if total < 12:
        return []
    t, Q = np.concatenate((at[:-1] - total, at[:-1], at[:-1] + total, [2 * total])), np.concatenate((P, P, P, P[:1]))
    go = lambda d: np.stack([np.interp(at[:-1] + d, t, Q[:, i]) for i in (0, 1)], -1)
    u, v = P - go(-3), go(3) - P
    turn = np.abs(np.degrees(np.arctan2(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0], (u * v).sum(-1))))
    out = []
    for i in np.argsort(-turn):
        if turn[i] < 42:
            break
        if all(min(abs(at[i] - at[j]), total - abs(at[i] - at[j])) > 3 for j in out):
            out.append(int(i))
    return sorted(out)


def smooth(q, tol):
    """Le contour d'une image a des marches : on les gomme entre deux vrais angles, puis on repasse avec le moins de courbes possible"""
    P = np.array(flatten((True, q.tolist()), .05), np.float64)
    P = P[np.hypot(*(np.roll(P, -1, 0) - P).T) > 1e-6]
    if len(P) < 8:
        return q
    C = corners(P)
    whole = not C
    C = C or [int(P[:, 1].argmin())]
    out = []
    for i, j in zip(C, C[1:] + [C[0] + len(P)]):
        A = P[np.arange(i, j + 1) % len(P)]
        at = np.concatenate(([0.0], np.cumsum(np.hypot(*np.diff(A, axis=0).T))))
        n = max(2, round(at[-1] / .8))
        A = np.stack([np.interp(np.linspace(0, at[-1], n + 1), at, A[:, k]) for k in (0, 1)], -1)
        for _ in range(8):
            if whole:                                   # une courbe sans angle se lisse aussi à son point de départ
                B = A[:-1]
                B = (np.roll(B, 1, 0) + 2 * B + np.roll(B, -1, 0)) / 4
                A = np.concatenate((B, B[:1]))
            else:
                A[1:-1] = (A[:-2] + 2 * A[1:-1] + A[2:]) / 4
        m = min(2, n)
        t0, t1 = _unit(A[m] - A[0]), _unit(A[-1 - m] - A[-1])
        if whole:
            t0 = _unit(A[1] - A[-2])
            t1 = -t0
        B = []
        _cubic(A, t0, t1, tol, B)
        p = A[0]
        for a, b, e in B:
            out.append([*p, *a, *b])
            p = e
    R = np.array(out)                                   # une ligne par courbe : départ, poignée de départ, poignée d'arrivée
    return np.concatenate((R[:, :2], np.roll(R[:, 4:], 1, 0), R[:, 2:4]), 1) if len(R) > 1 else q


def lean(P):
    """Sans les points posés au milieu d'une ligne droite : le tracé reste facile à retoucher"""
    a, b = np.roll(P, 1, 0)[:, :2], np.roll(P, -1, 0)[:, :2]
    p = P[:, :2]

    def off(x, u, v):
        """Distance de x à la droite u-v"""
        d = v - u
        n = np.maximum(np.hypot(*d.T), 1e-9)
        return np.abs(d[:, 0] * (x - u)[:, 1] - d[:, 1] * (x - u)[:, 0]) / n
    into = np.maximum(off(P[:, 2:4], a, p), off(np.roll(P, 1, 0)[:, 4:], a, p)) < .06
    after = np.roll(into, -1)
    drop = into & after & (off(p, a, b) < .06) & (((p - a) * (b - p)).sum(-1) > 0)
    drop &= ~np.roll(drop, 1) | (np.arange(len(P)) % 2 == 0)
    straight = np.flatnonzero(into & after)
    Q = P.copy()
    Q[into, 2:4] = p[into]                              # un côté droit n'a pas besoin de poignées
    Q[after, 4:] = p[after]
    return Q[~drop] if len(straight) and (~drop).sum() > 2 else Q


def islands(subs):
    """Un tracé de plusieurs morceaux → une liste de tracés, chacun avec ses trous"""
    ring = [np.array([p[:2] for p in P]) for _z, P in subs]
    size = [abs(shoelace(r.tolist())) for r in ring]
    order = sorted(range(len(subs)), key=lambda i: -size[i])
    level, inside = {}, {}
    for n, i in enumerate(order):
        up = [j for j in order[:n] if (ring[i].min(0) >= ring[j].min(0) - .01).all() and (ring[i].max(0) <= ring[j].max(0) + .01).all()
              and abs(winding([ring[j].tolist()], ring[i][:1])[0]) == 1]
        level[i], inside[i] = len(up), up
    out = {i: [subs[i]] for i in order if level[i] % 2 == 0}
    for i in order:
        if level[i] % 2:
            out[max(inside[i], key=lambda j: level[j])].append(subs[i])
    return [out[i] for i in order if i in out]


# ---------------------------------------------------------------- le document
def zones(a, how, many, limit, least):
    """→ (zone par pixel, -1 pour rien ; couleurs vues, de la plus étendue à la plus petite)"""
    seen = a[..., 3] > .5
    if not seen.any():
        raise ValueError("Cette image est entièrement transparente")
    if how == "INK":
        lum = a[..., :3] @ np.array([.3, .59, .11], np.float32)
        L = np.where(seen & (lum < limit), 0, -1).astype(np.int16)
    else:
        L = np.where(seen, nearest(a, palette(a, seen, many)), -1).astype(np.int16)
    L = tidy(L, a, least)
    n = np.bincount(L[L >= 0].ravel(), minlength=1)
    order = [i for i in np.argsort(-n) if n[i]]
    rank = np.full(len(n) + 1, -1, np.int16)            # la dernière case sert au vide
    rank[order] = np.arange(len(order))
    good, col = calm(a), []
    for i in order:
        m = L == i
        m = m & good if (m & good).sum() > 20 else m
        col.append(tuple(float(v) for v in np.median(a[m][:, :3], 0)))
    return rank[L], col


def document(img, name, how="COLOR", many=8, limit=.5, least=20, split=False, bare=False):
    """L'image en formes → un document (shapes2d.py). least : surface des taches ignorées, en pixels ; bare : sans la couleur du fond"""
    src = pixels(img)
    a, k = sized(src)
    L, col = zones(a, how, many, limit, least * k * k)
    skip = None
    if bare and how != "INK":
        edge = np.concatenate([L[0], L[-1], L[:, 0], L[:, -1]])
        edge = edge[edge >= 0]
        skip = int(np.bincount(edge).argmax()) if len(edge) else None
    doc = Doc(name, src.shape[1], src.shape[0], Group(name))
    with Tracer() as trace:
        for i, c in enumerate(col):
            if i == skip:
                continue
            m = L == i
            under = m
            for _ in range(max(1, round(k))):            # un pixel de plus, seulement sous les zones posées au-dessus
                g = under
                for y, x in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    g = g | shift(under, y, x)
                under = m | (g & (L > i))
            subs = trace(under, k)
            if not subs:
                continue
            title = "Tracé" if how == "INK" else "Couleur #%02x%02x%02x" % tuple(round(v * 255) for v in c)
            L_ = islands(subs) if split else [subs]
            if split and len(L_) + len(doc.root.kids) > MOST:
                L_ = [subs]
                doc.notes["couleurs aux formes trop nombreuses, laissées en un seul calque"] += 1
            doc.root.kids += [Shape(f"{title} {n + 1}" if len(L_) > 1 else title, q, c, rule="evenodd") for n, q in enumerate(L_)]
    if not doc.root.kids:
        raise ValueError("Aucune forme trouvée dans cette image : essayer un autre seuil, ou plus de couleurs")
    return doc
