"""Un document vectoriel tel que lu dans un SVG, un .ai ou un PDF, avant d'en faire des calques. Unités : pixels du document, Y vers le bas.
Rien de Blender ici. Une matrice est (a, b, c, d, e, f) : x' = ax + cy + e, y' = bx + dy + f. Un point est [x, y, gauche x, gauche y, droite x, droite y]."""
import math
from collections import Counter
from dataclasses import dataclass, field

IDENT = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
KAPPA = .5522847498


def mul(m, n):
    """n d'abord, puis m"""
    a, b, c, d, e, f = m
    p, q, r, s, t, u = n
    return a * p + c * q, b * p + d * q, a * r + c * s, b * r + d * s, a * t + c * u + e, b * t + d * u + f


def at(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def det(m):
    return m[0] * m[3] - m[1] * m[2]


def inverse(m):
    k = det(m)
    if abs(k) < 1e-12:
        return None
    a, b, c, d, e, f = m
    return d / k, -b / k, -c / k, a / k, (c * f - d * e) / k, (b * e - a * f) / k


def finite(*v):
    return all(isinstance(x, (int, float)) and abs(x) < 1e7 for x in v)       # écarte aussi NaN


@dataclass
class Grad:
    """Dégradé : `m` envoie son repère (axe de 0 à 1, ou cercle de rayon 1) dans le document"""
    radial: bool
    stops: list                                         # [(position, (r, v, b) sRVB, opacité)]
    m: tuple = IDENT
    spread: str = "pad"
    focal: tuple = (0.0, 0.0)
    inner: float = 0.0                                  # rayon du cercle de départ
    clear: tuple = (False, False)                       # rien avant le début, rien après la fin

    def mean(self):
        s = self.stops
        return tuple(sum(q[1][i] for q in s) / len(s) for i in range(3)) if s else (.5, .5, .5)


@dataclass
class Shape:
    name: str
    subs: list                                          # [(fermé, [points])]
    fill: object = None                                 # (r, v, b), Grad ou None
    line: object = None
    width: float = 1.0
    rule: str = "nonzero"
    cap: int = 1                                        # 0 rondes, 1 plates, 2 carrées : l'ordre de l'effet Contour
    join: int = 1                                       # 0 arrondis, 1 vifs, 2 biseautés
    limit: float = 4.0
    dash: tuple = ()
    shift: float = 0.0
    fill_a: float = 1.0
    line_a: float = 1.0
    opacity: float = 1.0
    mode: str = "NORMAL"
    hidden: bool = False
    blur: float = 0.0
    shadow: tuple = None                                # ombre portée : (x, y, flou, couleur, opacité)


@dataclass
class Picture:
    name: str
    m: tuple                                            # le carré unité (Y vers le bas) dans le document
    path: str = ""
    size: tuple = (0, 0)
    opacity: float = 1.0
    mode: str = "NORMAL"
    hidden: bool = False


@dataclass
class Words:
    name: str
    body: str
    m: tuple
    size: float
    fill: object = (0, 0, 0)
    family: str = ""
    bold: bool = False
    italic: bool = False
    anchor: str = "start"
    opacity: float = 1.0
    mode: str = "NORMAL"
    hidden: bool = False
    line: object = None
    width: float = 1.0
    track: float = 0.0
    shadow: tuple = None


@dataclass
class Group:
    name: str = ""
    kids: list = field(default_factory=list)
    opacity: float = 1.0
    mode: str = "NORMAL"
    hidden: bool = False
    clip: list = None                                   # formes qui, ensemble, découpent le groupe
    luma: object = None                                 # groupe ou image dont la luminance découpe
    alpha: bool = False                                 # `luma` découpe par sa transparence
    flat: bool = False                                  # à dessiner dans une image : trop de petites formes pour des calques
    over: object = None                                 # élément déjà visible du document, dont la transparence découpe ce groupe
    keep: int = 0                                       # 1 : groupe nommé, 2 : vrai calque du document, toujours un dossier
    shadow: tuple = None


@dataclass
class Doc:
    name: str
    w: float
    h: float
    root: Group
    notes: Counter = field(default_factory=Counter)


class Path:
    """Accumule un tracé, transformé au passage"""

    def __init__(self, m=IDENT):
        self.m, self.subs, self.cur, self.pen = m, [], None, (0.0, 0.0)

    def _p(self, x, y):
        return at(self.m, x, y)

    def move(self, x, y):
        self.end()
        self.pen, (u, v) = (x, y), self._p(x, y)
        self.cur = [[u, v, u, v, u, v]]
        self.start = (x, y)

    def line(self, x, y):
        if self.cur is None:
            self.move(*self.pen)
        self.pen, (u, v) = (x, y), self._p(x, y)
        q = self.cur[-1]
        if abs(q[0] - u) + abs(q[1] - v) > 1e-6:        # deux points confondus n'ont pas de direction
            self.cur.append([u, v, u, v, u, v])

    def curve(self, a, b, c, d, x, y):
        if self.cur is None:
            self.move(*self.pen)
        self.pen = (x, y)
        (a, b), (c, d), (u, v), q = self._p(a, b), self._p(c, d), self._p(x, y), self.cur[-1]
        if max(abs(q[0] - u), abs(q[1] - v), abs(q[0] - a), abs(q[1] - b), abs(q[0] - c), abs(q[1] - d)) < 1e-6:
            return
        q[4], q[5] = a, b
        self.cur.append([u, v, c, d, u, v])

    def quad(self, a, b, x, y):
        u, v = self.pen
        self.curve(u + (a - u) * 2 / 3, v + (b - v) * 2 / 3, x + (a - x) * 2 / 3, y + (b - y) * 2 / 3, x, y)

    def close(self):
        c = self.cur
        if c:
            if len(c) > 1 and abs(c[0][0] - c[-1][0]) + abs(c[0][1] - c[-1][1]) < 1e-4:
                c[0][2:4] = c[-1][2:4]
                c.pop()
            self.subs.append((True, c))
            self.cur, self.pen = None, self.start

    def end(self):
        c = self.cur
        if c and len(c) > 2 and abs(c[0][0] - c[-1][0]) + abs(c[0][1] - c[-1][1]) < 1e-4:
            return self.close()                         # revenu à son départ : fermé de fait
        if c:
            self.subs.append((False, c))
        self.cur = None

    def rect(self, x, y, w, h, rx=0.0, ry=0.0):
        rx, ry = min(abs(rx), abs(w) / 2), min(abs(ry), abs(h) / 2)
        if rx <= 0 or ry <= 0:
            self.move(x, y)
            for q in ((x + w, y), (x + w, y + h), (x, y + h)):
                self.line(*q)
        else:
            kx, ky, X, Y = rx * (1 - KAPPA), ry * (1 - KAPPA), x + w, y + h
            self.move(x + rx, y)
            for q in ((X - rx, y, X - kx, y, X, y + ky, X, y + ry), (X, Y - ry, X, Y - ky, X - kx, Y, X - rx, Y), (x + rx, Y, x + kx, Y, x, Y - ky, x, Y - ry), (x, y + ry, x, y + ky, x + kx, y, x + rx, y)):
                self.line(*q[:2])
                self.curve(*q[2:])
        self.close()

    def oval(self, cx, cy, rx, ry):
        kx, ky = rx * KAPPA, ry * KAPPA
        self.move(cx + rx, cy)
        self.curve(cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry)
        self.curve(cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy)
        self.curve(cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry)
        self.curve(cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy)
        self.close()

    def arc(self, rx, ry, turn, large, sweep, x, y):
        """Arc d'ellipse du SVG, découpé en quarts de tour"""
        x0, y0 = self.pen
        rx, ry = abs(rx), abs(ry)
        if rx < 1e-9 or ry < 1e-9 or (x0, y0) == (x, y):
            self.line(x, y)
            return
        t = math.radians(turn)
        c, s, dx, dy = math.cos(t), math.sin(t), (x0 - x) / 2, (y0 - y) / 2
        u, v = c * dx + s * dy, c * dy - s * dx
        k = (u / rx) ** 2 + (v / ry) ** 2
        if k > 1:
            rx, ry = rx * math.sqrt(k), ry * math.sqrt(k)
        q = (rx * ry) ** 2 - (rx * v) ** 2 - (ry * u) ** 2
        k = math.sqrt(max(0.0, q / max((rx * v) ** 2 + (ry * u) ** 2, 1e-30))) * (-1 if bool(large) == bool(sweep) else 1)
        cu, cv = k * rx * v / ry, -k * ry * u / rx
        cx, cy = c * cu - s * cv + (x0 + x) / 2, s * cu + c * cv + (y0 + y) / 2
        a = math.atan2((v - cv) / ry, (u - cu) / rx)
        d = math.atan2((-v - cv) / ry, (-u - cu) / rx) - a
        if sweep and d < 0:
            d += 2 * math.pi
        elif not sweep and d > 0:
            d -= 2 * math.pi
        n = max(1, math.ceil(abs(d) / (math.pi / 2) - 1e-6))
        w = 4 / 3 * math.tan(d / n / 4)
        pt = lambda p, q: (cx + c * rx * p - s * ry * q, cy + s * rx * p + c * ry * q)
        for i in range(n):
            a0, a1 = a + d * i / n, a + d * (i + 1) / n
            c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
            self.curve(*pt(c0 - w * s0, s0 + w * c0), *pt(c1 + w * s1, s1 - w * c1), *(pt(c1, s1) if i < n - 1 else (x, y)))

    def done(self):
        self.end()
        return [s for s in self.subs if s[1] and finite(*(v for p in s[1] for v in p))]


def transform(subs, m):
    return [(z, [[*at(m, *p[:2]), *at(m, *p[2:4]), *at(m, *p[4:])] for p in P]) for z, P in subs]


def moved(item, m):
    """Copie d'un élément (groupe compris), transformée"""
    from copy import copy
    q = copy(item)
    k = math.sqrt(abs(det(m)))
    if isinstance(q, Group):
        q.kids = [moved(x, m) for x in q.kids]
        q.clip = [moved(x, m) for x in q.clip] if q.clip is not None else None
        q.luma = moved(q.luma, m) if q.luma is not None else None
    elif isinstance(q, Shape):
        q.subs, q.width, q.blur, q.dash, q.shift = transform(q.subs, m), q.width * k, q.blur * k, tuple(v * k for v in q.dash), q.shift * k
        for n in ("fill", "line"):
            g = getattr(q, n)
            if isinstance(g, Grad):
                g = copy(g)
                g.m = mul(m, g.m)
                setattr(q, n, g)
    else:
        q.m = mul(m, q.m)
    return q


def segments(sub):
    z, P = sub
    n = len(P)
    return [(P[i], P[(i + 1) % n]) for i in range(n if z and n > 1 else n - 1)]


def straight(a, b, e=1e-4):
    return abs(a[4] - a[0]) + abs(a[5] - a[1]) < e and abs(b[2] - b[0]) + abs(b[3] - b[1]) < e


def bounds(subs):
    """Cadre exact, courbes comprises → (x0, y0, x1, y1)"""
    X, Y = [], []
    for s in subs:
        for p in s[1]:
            X.append(p[0])
            Y.append(p[1])
        for a, b in segments(s):
            if straight(a, b):
                continue
            for k, out in ((0, X), (1, Y)):
                p0, p1, p2, p3 = a[k], a[4 + k], b[2 + k], b[k]
                A, B, C = p3 - 3 * p2 + 3 * p1 - p0, 2 * (p2 - 2 * p1 + p0), p1 - p0
                if abs(A) < 1e-12:
                    T = [-C / B] if abs(B) > 1e-12 else []
                else:
                    D = B * B - 4 * A * C
                    T = [(-B + r * math.sqrt(D)) / (2 * A) for r in (1, -1)] if D >= 0 else []
                for t in T:
                    if 0 < t < 1:
                        u = 1 - t
                        out.append(u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3)
    return (min(X), min(Y), max(X), max(Y)) if X else (0.0, 0.0, 0.0, 0.0)


def is_rect(subs):
    """Un rectangle droit → ses bornes, sinon None"""
    if len(subs) != 1 or len(subs[0][1]) not in (4, 5):
        return None
    P = subs[0][1]
    if len(P) == 5:
        if abs(P[0][0] - P[4][0]) + abs(P[0][1] - P[4][1]) > 1e-3:
            return None
        P = P[:4]
    if not all(straight(P[i], P[(i + 1) % 4], .01) for i in range(4)):
        return None
    x0, y0, x1, y1 = bounds(subs)
    e = 1e-3 * max(1.0, x1 - x0, y1 - y0)
    ok = all(min(abs(p[0] - x0), abs(p[0] - x1)) < e and min(abs(p[1] - y0), abs(p[1] - y1)) < e for p in P) and len({(abs(p[0] - x0) < e, abs(p[1] - y0) < e) for p in P}) == 4
    return (x0, y0, x1, y1) if ok else None


def flatten(sub, tol=.1):
    """Le tracé en segments droits"""
    out = [tuple(sub[1][0][:2])] if sub[1] else []
    for a, b in segments(sub):
        if not straight(a, b):
            d = max(math.hypot(a[0] - 2 * a[4] + b[2], a[1] - 2 * a[5] + b[3]), math.hypot(a[4] - 2 * b[2] + b[0], a[5] - 2 * b[3] + b[1]))
            n = min(48, max(2, math.ceil(math.sqrt(.75 * d / tol))))
            for i in range(1, n):
                t = i / n
                u = 1 - t
                k = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
                out.append((k[0] * a[0] + k[1] * a[4] + k[2] * b[2] + k[3] * b[0], k[0] * a[1] + k[1] * a[5] + k[2] * b[3] + k[3] * b[1]))
        out.append((b[0], b[1]))
    if len(out) > 1 and math.dist(out[0], out[-1]) < 1e-9:
        out.pop()
    return out


def edges(polys):
    import numpy as np
    A = np.array([p for q in polys for p in q], np.float64)
    B = np.array([p for q in polys for p in (*q[1:], q[0])], np.float64)
    return A, B


def crosses(polys, most=3000):
    """Le contour se coupe-t-il quelque part ? None s'il est trop long pour le dire"""
    import numpy as np
    A, B = edges(polys)
    n = len(A)
    if n < 4:
        return False
    if n > most:
        return None
    side = lambda p, q, r: (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
    ln = np.maximum(np.hypot(*(B - A).T), 1e-9)
    for i in range(0, n, 256):
        a, b = A[i:i + 256, None], B[i:i + 256, None]
        d1, d2 = side(a, b, A[None]) / ln[i:i + 256, None], side(a, b, B[None]) / ln[i:i + 256, None]
        d3, d4 = side(A[None], B[None], a) / ln[None], side(A[None], B[None], b) / ln[None]
        e = 2e-3
        if (((d1 > e) & (d2 < -e) | (d1 < -e) & (d2 > e)) & ((d3 > e) & (d4 < -e) | (d3 < -e) & (d4 > e))).any():
            return True
    return False


def winding(polys, pts):
    """Nombre de tours du contour autour de chaque point"""
    import numpy as np
    A, B = edges(polys)
    out = np.zeros(len(pts), np.int64)
    for i in range(0, len(pts), 512):
        P = np.asarray(pts[i:i + 512], np.float64)[:, None]
        up, down = (A[None, :, 1] <= P[..., 1]) & (B[None, :, 1] > P[..., 1]), (A[None, :, 1] > P[..., 1]) & (B[None, :, 1] <= P[..., 1])
        s = (B - A)[None, :, 0] * (P[..., 1] - A[None, :, 1]) - (P[..., 0] - A[None, :, 0]) * (B - A)[None, :, 1]
        out[i:i + 512] = (up & (s > 0)).sum(1) - (down & (s < 0)).sum(1)
    return out


def shoelace(q):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, (*q[1:], q[0]))) / 2


def even(subs, rule):
    """Blender remplit une région sur deux. → (tracés qui donnent la même image avec cette règle, faut-il souder les croisements ?, aire attendue)"""
    full = [s for s in subs if len(s[1]) > 2 or len(s[1]) == 2 and not all(straight(a, b) for a, b in segments((True, s[1])))]
    if not full:
        return [], False, 0.0
    polys = [flatten((True, s[1])) for s in full]
    if crosses(polys):
        return full, True, 0.0
    if len(full) == 1:
        return full, False, abs(shoelace(polys[0]))
    pts, own = [], []
    for n, q in enumerate(polys):                       # de part et d'autre de ses plus longs côtés
        for i in sorted(range(len(q)), key=lambda k: -math.dist(q[k], q[(k + 1) % len(q)]))[:5]:
            (x0, y0), (x1, y1) = q[i], q[(i + 1) % len(q)]
            d = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny, x, y = (y0 - y1) / d * .01, (x1 - x0) / d * .01, (x0 + x1) / 2, (y0 + y1) / 2
            pts += (x + nx, y + ny), (x - nx, y - ny)
            own.append(n)
    W, out, area = [bool(w) if rule == "nonzero" else bool(w % 2) for w in winding(polys, pts)], [], 0.0
    sides = [[] for _ in full]
    for n, a, b in zip(own, W[::2], W[1::2]):
        sides[n].append((a, b))
    for s, q, S in zip(full, polys, sides):
        if len({a != b for a, b in S}) > 1:             # un côté sépare le plein du vide, un autre non : deux tracés partagent un bord
            return full, True, 0.0
        a, b = S[0]
        if a != b:                                      # une vraie frontière entre plein et vide
            out.append(s)
            k = shoelace(q)
            area += abs(k) if (a if k > 0 else b) else -abs(k)
    return out, False, area


def shapes_of(item):
    """Toutes les formes, images et textes d'un groupe"""
    if isinstance(item, Group):
        for k in item.kids:
            yield from shapes_of(k)
    else:
        yield item


def frame(item):
    """Cadre d'un élément, trait compris"""
    if isinstance(item, Group):
        B = [frame(k) for k in item.kids]
        B = [b for b in B if b]
        return (min(b[0] for b in B), min(b[1] for b in B), max(b[2] for b in B), max(b[3] for b in B)) if B else None
    if isinstance(item, Shape):
        x0, y0, x1, y1 = bounds(item.subs)
        e = item.width * (item.limit if item.join == 1 else 1) / 2 if item.line is not None else 0
        return x0 - e, y0 - e, x1 + e, y1 + e
    if isinstance(item, Picture):
        P = [at(item.m, x, y) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
        return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)
    return None                                         # texte : on ne sait pas


# ---------------------------------------------------------------- mise au propre
FOLDERS = 150                                           # Blender ralentit beaucoup au-delà


def plain(g):
    return not g.flat and g.clip is None and g.luma is None and g.over is None and g.mode == "NORMAL" and g.shadow is None


def undo(g):
    """Défait un groupe : ses éléments prennent son opacité et son œil, et son nom s'il n'y en a qu'un"""
    for q in g.kids:
        q.opacity, q.hidden = q.opacity * g.opacity, q.hidden or g.hidden
    if len(g.kids) == 1 and g.name:
        q = g.kids[0]
        if not isinstance(q, Group) or not q.name or g.keep >= q.keep:
            q.name = g.name
    return g.kids


def fewer(doc):
    """Trop de groupes : on défait les plus petits et les plus profonds"""
    G = []

    def walk(g, deep):
        for k in g.kids:
            if isinstance(k, Group):
                walk(k, deep + 1)
                G.append((k.keep == 2, -deep if deep > 1 else 0, sum(1 for _ in shapes_of(k)), len(G), k, g))
    walk(doc.root, 0)
    extra = len(G) - FOLDERS
    for *_q, k, _g in sorted(q for q in G if plain(q[4]))[:max(0, extra)]:
        k.keep = -1
    if extra > 0:
        def clear(g):
            out = []
            for k in g.kids:
                if isinstance(k, Group):
                    clear(k)
                    if k.keep == -1:
                        doc.notes["petits groupes défaits (il y en avait trop pour Blender)"] += 1
                        out += undo(k)
                        continue
                out.append(k)
            g.kids = out
        clear(doc.root)


def tidy(doc, most=1500):
    """Enlève ce qui ne se voit pas et ce qui ne sert à rien : groupes vides ou d'un seul élément, découpes plus grandes que leur contenu"""
    page = (0, 0, doc.w, doc.h)

    def walk(g):
        out = []
        for k in g.kids:
            if isinstance(k, Group):
                k = walk(k)
                if k is None:
                    continue
                if k.flat:
                    out.append(k)
                    continue
                if plain(k) and (len(k.kids) == 1 and k.keep < 2 and not k.hidden or not k.keep and (not k.name or k.opacity == 1 and len(k.kids) == 1)):
                    out += undo(k)
                    continue
                out.append(k)
            elif isinstance(k, Shape):
                if k.fill is None and k.line is None or not k.subs:
                    doc.notes["tracés sans fond ni contour, laissés de côté"] += 1
                    continue
                out.append(k)
            else:
                out.append(k)
        g.kids = out
        if g.clip is not None:
            b = frame(g)
            r = is_rect(g.clip[0].subs) if len(g.clip) == 1 else None
            if r and b and all(p <= q + .05 for p, q in zip(r[:2], b[:2])) and all(p >= q - .05 for p, q in zip(r[2:], b[2:])):
                g.clip = None                           # tout tient dedans
            elif r and all(p <= q + .6 for p, q in zip(r[:2], page[:2])) and all(p >= q - .6 for p, q in zip(r[2:], page[2:])):
                g.clip = None                           # la découpe est la page elle-même
        return g if out or g.keep and g is doc.root else None
    walk(doc.root)
    fewer(doc)
    count = sum(1 for _ in shapes_of(doc.root))
    if count > 300:
        blend(doc.root, doc.notes)
    return sum(1 for _ in shapes_of(doc.root))


def look(s):
    """Ce qui doit être pareil pour que deux formes tiennent dans un seul calque"""
    if not isinstance(s, Shape) or isinstance(s.fill, Grad) or s.mode != "NORMAL" or s.blur or s.shadow:
        return None
    return s.fill, s.line, round(s.width, 3) if s.line is not None else 0, s.cap, s.join, s.dash, s.fill_a, s.line_a, s.opacity, s.hidden, s.rule


def blend(g, notes):
    """Beaucoup de formes : celles qui se suivent, de même aspect et sans se toucher, partagent un calque"""
    out = []
    for k in g.kids:
        if isinstance(k, Group) and not k.flat:
            blend(k, notes)
        a, b = out[-1] if out else None, frame(k) if isinstance(k, Shape) else None
        if a is not None and look(k) is not None and look(a) == look(k) and len(a.subs) + len(k.subs) < 400:
            if all(b[0] > q[2] or b[2] < q[0] or b[1] > q[3] or b[3] < q[1] for q in a_frames(a)):
                a.subs = a.subs + k.subs
                a.frames.append(b)
                notes["formes voisines de même couleur, réunies dans un même calque"] += 1
                continue
        out.append(k)
    g.kids = out


def a_frames(s):
    if not hasattr(s, "frames"):
        s.frames = [frame(s)]
    return s.frames


def repeat(shape, subs, one, cell, M, notes, step=None):
    """Motif : le groupe `one` répété dans les cases (x, y, l, h) du repère M, découpé par la forme → groupe, ou None"""
    x, y, w, h = cell
    sx, sy = step or (w, h)
    b, k = bounds(transform(subs, inverse(M))), math.sqrt(abs(det(M)))
    I, J = range(math.floor((b[0] - x - w) / sx) + 1, math.ceil((b[2] - x) / sx)), range(math.floor((b[1] - y - h) / sy) + 1, math.ceil((b[3] - y) / sy))
    L = list(shapes_of(one))
    side = lambda q: max(q[2] - q[0], q[3] - q[1])
    tiny = all(isinstance(q, Shape) and side(bounds(q.subs)) * k < 1.2 for q in L)
    if not L or tiny or len(L) * len(I) * len(J) > 6000:
        notes["motifs trop fins, laissés de côté"] += 1
        return None
    spots = [mul(M, (1, 0, 0, 1, i * sx, j * sy)) if step else mul(M, (1, 0, 0, 1, x + i * w, y + j * h)) for j in J for i in I]
    if all(look(q) is not None for q in L) and not any(isinstance(q, Group) for q in one.kids):
        same, kids = {}, []                             # un calque par aspect, avec toutes ses répétitions
        for q in L:
            if look(q) in same:
                same[look(q)].subs = same[look(q)].subs + q.subs
            else:
                same[look(q)] = q
        for q in same.values():
            q.subs, q.width = [s for n in spots for s in transform(q.subs, n)], q.width * k
            kids.append(q)
    elif len(L) * len(spots) > 400:
        notes["motifs trop fins, laissés de côté"] += 1
        return None
    else:
        kids = [moved(q, n) for n in spots for q in one.kids]
    return Group("Motif", kids, shape.fill_a, clip=[Shape("", subs, (1, 1, 1), rule=shape.rule)], flat=sum(len(q.subs) if isinstance(q, Shape) else 5 for q in kids) > 250)


# ---------------------------------------------------------------- dégradés
def to_linear(c):
    return tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c)


def to_srgb(c):
    return tuple(12.92 * v if v <= .0031308 else 1.055 * max(v, 0) ** (1 / 2.4) - .055 for v in c)


def ramp(stops, most=32):
    """Étapes pour une rampe calculée en lumière linéaire : on en ajoute là où le mélange s'écarterait de celui du document"""
    S = []
    for t, c, a in sorted(((min(1.0, max(0.0, t)), tuple(min(1.0, max(0.0, v)) for v in c), min(1.0, max(0.0, a))) for t, c, a in stops), key=lambda q: q[0]):
        if len(S) > 1 and S[-1][0] == t and S[-2][0] == t:
            S.pop()
        S.append((t, c, a))
    if len(S) > most:
        S = [S[round(i * (len(S) - 1) / (most - 1))] for i in range(most)]

    def gap(p, q):
        """Pire écart au milieu, en niveaux de 0 à 255"""
        lin = to_srgb(tuple((x + y) / 2 for x, y in zip(to_linear(p[1]), to_linear(q[1]))))
        return max(abs(v - (x + y) / 2) for v, x, y in zip(lin, p[1], q[1])) * 255 if q[0] - p[0] > .01 else 0
    while len(S) < most:
        G = [gap(p, q) for p, q in zip(S, S[1:])]
        if not G or max(G) < 3:
            break
        i = G.index(max(G))
        p, q = S[i], S[i + 1]
        S.insert(i + 1, ((p[0] + q[0]) / 2, tuple((x + y) / 2 for x, y in zip(p[1], q[1])), (p[2] + q[2]) / 2))
    return S
