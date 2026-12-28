"""Les formes d'un .fla → formes du document neutre (shapes2d.py). Rien de Blender ici.
Le fichier ne range pas des contours mais des bords : chaque trait de crayon dit quelle couleur il a à sa gauche, à sa droite, et sur lui.
Pour retrouver un fond, on ramasse tous les bords qui le touchent, tournés dans le même sens, et on les enchaîne bout à bout.
Les points s'écrivent en vingtièmes de pixel, parfois avec une fraction : on les garde en nombres entiers, sans quoi deux bords voisins ne se retrouveraient pas."""
import math
import re
import numpy as np
from .fla_lu import inside, matrix, num, rgb
from .shapes2d import IDENT, Grad, Group, Path, Picture, Shape, Words, det, moved, mul, transform
from .shapes_motif import repeat

ONE = 20 * 256                                          # un pixel, dans l'unité des points
SPAN = 819.2                                            # un dégradé est dessiné dans un carré de 1 638,4 pixels, que sa matrice met en place
CAPS, JOINS = {"none": 1, "square": 2}, {"miter": 1, "bevel": 2}
WORD = re.compile(r"[!|/\[\]]|S\d*|#[0-9A-Fa-f]+(?:\.[0-9A-Fa-f]+)?|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def fixed(w):
    """Un nombre du langage des bords, en 256es de vingtième de pixel"""
    if w[0] != "#":
        return round(float(w) * 256)
    a, _dot, b = w[1:].partition(".")
    v = int(a, 16)
    if len(a) >= 8 and v & 0x80000000:                  # négatif, écrit sur 32 bits, ou sur 24
        v -= 1 << 32
    elif len(a) == 6 and v & 0x800000:
        v -= 1 << 24
    return v * 256 + (round(int(b, 16) / 16 ** len(b) * 256) if b else 0)


def pieces(text):
    """« !x y|x y[cx cy x y » → [(départ, poignée ou None, arrivée)]"""
    out, pen, W, i = [], (0, 0), [w for w in WORD.findall(text) if w[0] != "S"], 0
    while i < len(W):
        n = {"!": 2, "|": 2, "/": 2, "[": 4, "]": 4}.get(W[i])
        if n is None or i + n >= len(W):
            raise ValueError("bord illisible")
        v = [fixed(w) for w in W[i + 1:i + 1 + n]]
        p = v[-2], v[-1]
        if W[i] != "!":
            c = (v[0], v[1]) if n == 4 else None
            if p != pen or c not in (None, p):
                out.append((pen, c, p))
        pen, i = p, i + 1 + n
    return out


def back(q):
    """Le même bord, dans l'autre sens"""
    c = q[1]
    return q[2], c if c is None or len(c) == 2 else (*c[2:], *c[:2]), q[0]


def loops(L):
    """Bords orientés d'un même fond → [suite de bords qui revient à son départ], et combien n'y reviennent pas"""
    start, used, out, bad = {}, [False] * len(L), [], 0
    for i, q in enumerate(L):
        start.setdefault(q[0], []).append(i)
    for q in start.values():
        q.reverse()
    for i, q in enumerate(L):
        if used[i]:
            continue
        home, line, k = q[0], [], i
        while k is not None:
            used[k] = True
            line.append(L[k])
            end = L[k][2]
            if end == home:
                break
            S = start.get(end, [])
            while S and used[S[-1]]:
                S.pop()
            k = S[-1] if S else None
        bad += line[-1][2] != home
        out.append(line)
    return out, bad


def lines(L, knots=()):
    """Bords d'un même contour → lignes aussi longues que possible. À un carrefour, ou à un de ces points, la ligne s'arrête"""
    near = {}
    for i, (a, _c, b) in enumerate(L):
        near.setdefault(a, []).append(i)
        near.setdefault(b, []).append(i)
    used, out = [False] * len(L), []

    def follow(i, end):
        """À partir du bord i, en sortant par end"""
        line = []
        while len(near[end]) == 2 and end not in knots:
            i = next((k for k in near[end] if not used[k]), None)
            if i is None:
                break
            used[i] = True
            q = L[i] if L[i][0] == end else back(L[i])
            line.append(q)
            end = q[2]
        return line
    for i, q in enumerate(L):
        if not used[i]:
            used[i] = True
            after = follow(i, q[2])
            out.append([back(k) for k in reversed(follow(i, q[0]))] + [q] + after)
    return out


def outline(L):
    """Suites de bords → tracés du document"""
    P = Path()
    for line in L:
        P.move(line[0][0][0] / ONE, line[0][0][1] / ONE)
        for _a, c, b in line:
            if c is None:
                P.line(b[0] / ONE, b[1] / ONE)
            elif len(c) == 2:
                P.quad(c[0] / ONE, c[1] / ONE, b[0] / ONE, b[1] / ONE)
            else:                                       # refait par lighter, déjà en pixels
                P.curve(*c, b[0] / ONE, b[1] / ONE)
        P.end()
    return [s for s in P.done() if len(s[1]) > 1]


# ---------------------------------------------------------------- alléger
BUSY, NEAR = 300, .12                                   # bords : au-delà, le dessin est allégé ; écart permis, en pixels


def lighter(E):
    """Un dessin fait à main levée ou décalqué d'une image a des dizaines de milliers de bords. On les remplace par de longues courbes, à un dixième de pixel près.
    E : [(bords, à gauche, à droite, contour)]. Une frontière est refaite une seule fois pour ses deux côtés : aucun jour n'apparaît entre deux couleurs"""
    if sum(len(q[0]) for q in E) < BUSY:
        return E
    near, kinds = {}, {}
    for L, *kind in E:
        for a, _c, b in L:
            for p in (a, b):
                near[p] = near.get(p, 0) + 1
                kinds.setdefault(p, set()).add(tuple(kind))
    knots = {p for p, n in near.items() if n != 2 or len(kinds[p]) > 1}
    runs, out = [], []
    for L, *kind in E:
        new = []
        out.append((new, *kind))
        for line in lines(L, knots):
            P, begin, hard = [line[0][0]], line[0][0], []
            for a, c, b in line:
                if c is None:
                    if abs(a[0] - b[0]) + abs(a[1] - b[1]) > 4 * ONE:      # une vraie droite reste une droite
                        hard += [len(P) - 1, len(P)]
                else:
                    P.append(((a[0] + 2 * c[0] + b[0]) / 4, (a[1] + 2 * c[1] + b[1]) / 4))
                P.append(b)
            runs.append((np.array(P, float) / ONE, hard, begin, line[-1][2], new))
    longer(runs)
    return out


def longer(runs):
    """[(points, angles imposés, premier point, dernier point, liste à remplir)] : toutes les lignes du dessin à la fois, sinon c'est l'affaire d'une minute.
    On essaie une seule courbe pour 64 points ; trop loin du dessin, on essaie deux courbes de 32, et ainsi de suite"""
    P = np.concatenate([q[0] for q in runs])
    n = len(P)
    first = np.zeros(n, bool)
    last = np.zeros(n, bool)
    hard = np.zeros(n, bool)
    k = 0
    for Q, H, *_q in runs:
        first[k], last[k + len(Q) - 1] = True, True
        hard[[k + h for h in H]] = True
        k += len(Q)
    D = np.diff(P, axis=0, append=P[-1:])
    before = np.roll(D, 1, 0)
    w = np.arctan2(before[:, 0] * D[:, 1] - before[:, 1] * D[:, 0], (before * D).sum(1))
    cut = first | last | hard | (np.abs(w) > .5)
    mid = D + before
    T1, T0 = np.where(cut[:, None], before, mid), np.where(cut[:, None], D, mid)        # arrivée, départ
    T0 = T0 / np.maximum(np.hypot(*T0.T), 1e-9)[:, None]
    T1 = -T1 / np.maximum(np.hypot(*T1.T), 1e-9)[:, None]
    K = np.flatnonzero(cut)
    A, B = K[:-1], K[1:]
    real = ~last[A]
    A, B = A[real], B[real]
    done = []
    size = 64
    while size:
        many = (B - A) // size                          # autant de blocs entiers que possible, le reste attend la taille suivante
        S = np.repeat(A, many) + size * (np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many))
        A = A + many * size
        rest = A < B
        A, B = A[rest], B[rest]
        if len(S):
            c0, c1, far = bent(P[S[:, None] + np.arange(size + 1)], T0[S], T1[S + size])
            good = far <= NEAR if size > 1 else np.ones(len(S), bool)
            c0[good & (far > NEAR)] = np.nan            # deux points seulement : une droite vaut mieux qu'une courbe trop bombée
            done.append(np.column_stack((S, S + size, c0, c1))[good])
            A, B = np.concatenate((A, S[~good])), np.concatenate((B, S[~good] + size))
        size //= 2
    G = np.concatenate(done)
    G = G[G[:, 0].argsort()]
    whole = np.rint(P * ONE).astype(int).tolist()
    ends = np.searchsorted(G[:, 0], np.cumsum([len(q[0]) for q in runs]))
    i = 0
    for (_Q, _h, begin, end, new), j in zip(runs, ends.tolist()):
        a = begin
        for g, (_a, b, *c) in enumerate(G[i:j].tolist(), i):
            b = end if g == j - 1 else tuple(whole[int(b)])
            if a != b:
                new.append((a, None if c[0] != c[0] else tuple(c), b))
            a = b
        i = j


def bent(P, t0, t1):
    """Pour chaque suite de points (blocs × points × 2), la courbe la plus proche qui part et arrive dans ces directions → poignées, écart le plus grand"""
    a, b = P[:, 0], P[:, -1]
    far = np.hypot(*(b - a).T)
    if P.shape[1] == 2:
        t = (b - a) / np.maximum(far, 1e-9)[:, None]
        off = np.maximum(np.abs(t[:, 0] * t0[:, 1] - t[:, 1] * t0[:, 0]), np.abs(t[:, 0] * t1[:, 1] - t[:, 1] * t1[:, 0]))
        return a + t0 * far[:, None] / 3, b + t1 * far[:, None] / 3, off * far / 4
    u = np.cumsum(np.hypot(*np.moveaxis(np.diff(P, axis=1, prepend=P[:, :1]), 2, 0)), axis=1)
    long = np.maximum(u[:, -1], 1e-9)
    u = u / long[:, None]
    for turn in range(3):
        v = 1 - u
        b0, b1, b2, b3 = v ** 3, 3 * v * v * u, 3 * v * u * u, u ** 3
        R = P - (b0 + b1)[..., None] * a[:, None] - (b2 + b3)[..., None] * b[:, None]
        c00, c11, c01 = (b1 * b1).sum(1), (b2 * b2).sum(1), (b1 * b2).sum(1) * (t0 * t1).sum(1)
        x0, x1 = (b1 * (R * t0[:, None]).sum(2)).sum(1), (b2 * (R * t1[:, None]).sum(2)).sum(1)
        k = c00 * c11 - c01 * c01
        k = np.where(np.abs(k) < 1e-12, np.inf, k)
        l0, l1 = (x0 * c11 - x1 * c01) / k, (c00 * x1 - c01 * x0) / k
        poor = (np.minimum(l0, l1) < 1e-3 * long) | (np.maximum(l0, l1) > 2 * long)
        l0, l1 = np.where(poor, far / 3, l0), np.where(poor, far / 3, l1)
        p1, p2 = a + t0 * l0[:, None], b + t1 * l1[:, None]
        off = b0[..., None] * a[:, None] + b1[..., None] * p1[:, None] + b2[..., None] * p2[:, None] + b3[..., None] * b[:, None] - P
        if turn < 2:                                    # chaque point glisse vers l'endroit de la courbe le plus proche de lui
            V = 3 * ((v * v)[..., None] * (p1 - a)[:, None] + (2 * v * u)[..., None] * (p2 - p1)[:, None] + (u * u)[..., None] * (b - p2)[:, None])
            u = np.clip(u - (off * V).sum(2) / np.maximum((V * V).sum(2), 1e-9), 0, 1)
            u = np.maximum.accumulate(u, axis=1)
            u[:, 0], u[:, -1] = 0, 1
    return p1, p2, np.sqrt((off ** 2).sum(2).max(1))


# ---------------------------------------------------------------- couleurs
class Fill:
    """Un fond posé par une image de la bibliothèque"""

    def __init__(self, name, m):
        self.name, self.m = name, m


def paint(e, notes):
    """→ (couleur, dégradé ou image, opacité), ou None"""
    for p in e if e is not None else ():
        if p.tag == "SolidColor":
            return rgb(p.get("color", "#000000")), max(0.0, min(1.0, num(p, "alpha", 1.0)))
        if p.tag in {"LinearGradient", "RadialGradient"}:
            S = [(num(g, "ratio"), rgb(g.get("color", "#000000")), num(g, "alpha", 1.0)) for g in p if g.tag == "GradientEntry"]
            if not S:
                return None
            if len(S) == 1:
                return S[0][1], S[0][2]
            m, radial = matrix(p), p.tag[0] == "R"
            m = mul(m, (SPAN, 0, 0, SPAN, 0, 0) if radial else (2 * SPAN, 0, 0, 2 * SPAN, -SPAN, 0))
            if abs(det(m)) < 1e-9:
                return S[-1][1], S[-1][2]               # écrasé sur une ligne : seule la dernière couleur se voit
            focal = max(-.98, min(.98, num(p, "focalPointRatio")))
            return Grad(radial, S, m, {"reflect": "reflect", "repeat": "repeat"}.get(p.get("spreadMethod"), "pad"), (focal, 0.0)), 1.0
        if p.tag == "BitmapFill":
            a, b, c, d, x, y = matrix(p)
            return Fill(p.get("bitmapPath", ""), (a / 20, b / 20, c / 20, d / 20, x, y)), 1.0
    return None


def stroke(e, notes):
    """Le style d'un contour → réglages d'une forme, ou None"""
    s = next(iter(e), None) if e is not None else None
    if s is None:
        return None
    c = paint(s.find("fill"), notes) or ((0.0, 0.0, 0.0), 1.0)
    if isinstance(c[0], Fill):
        notes["contours en image, laissés de côté"] += 1
        return None
    if s.tag == "PaintBrushStroke":
        notes["traits au pinceau, ramenés à un trait simple"] += 1
    elif s.tag not in {"SolidStroke", "DashedStroke"}:
        notes["traits à motif (points, hachures…), ramenés à un trait simple"] += 1
    if s.find("VariablePointWidth") is not None:
        notes["traits de largeur variable, ramenés à une largeur constante"] += 1
    thin = s.get("solidStyle") == "hairline"
    dash = (num(s, "dash1", 4.0), num(s, "dash2", 4.0)) if s.tag == "DashedStroke" else ()
    return dict(line=c[0], line_a=c[1], width=1.0 if thin else max(.05, num(s, "weight", 1.0)), cap=CAPS.get(s.get("caps"), 0), join=JOINS.get(s.get("joints"), 0), limit=max(1.0, num(s, "miterLimit", 3.0)), dash=dash)


# ---------------------------------------------------------------- une forme
def pictures(name, subs, fill, al, image, notes):
    """Un fond en image : l'image, répétée s'il le faut, découpée par la forme"""
    path, size = image(fill.name)
    if not path or abs(det(fill.m)) < 1e-9:
        return Shape(name, subs, (.8, .8, .8), rule="evenodd", fill_a=al)
    w, h = size
    one = Group("", [Picture(name, (w, 0, 0, h, 0, 0), path, size)])
    return repeat(Shape(name, subs, (1.0, 1.0, 1.0), rule="evenodd", fill_a=al), subs, one, (0, 0, w, h), fill.m, notes)


def read(e, name, image, notes):
    """Un DOMShape, ou un rectangle ou un ovale gardé tel quel → éléments du document, du fond vers le devant"""
    if e.tag == "DOMShape":
        L = drawn(e, name, image, notes)
    else:
        L = primitive(e, name, image, notes)
    m = matrix(e)
    return L if m == IDENT else [moved(q, m) for q in L]


def make(name, subs, c, image, notes):
    if isinstance(c[0], Fill):
        return pictures(name, subs, c[0], c[1], image, notes)
    return Shape(name, subs, c[0], rule="evenodd", fill_a=c[1])


def drawn(e, name, image, notes):
    fills, rims = {}, {}
    F = {f.get("index"): paint(f, notes) for f in inside(e, "fills")}
    S = {s.get("index"): stroke(s, notes) for s in inside(e, "strokes")}
    E = []
    for q in inside(e, "edges"):
        text = q.get("edges")
        if not text:                                    # « cubics » : le souvenir des courbes d'origine, sans couleur ni contour
            continue
        try:
            P = pieces(text)
        except ValueError:
            notes["bords illisibles, laissés de côté"] += 1
            continue
        E.append((P, q.get("fillStyle0"), q.get("fillStyle1"), q.get("strokeStyle")))
    for P, a, b, s in lighter(E):
        if a != b:                                      # la même couleur des deux côtés : ce n'est pas une frontière
            if F.get(b):
                fills.setdefault(b, []).extend(P)
            if F.get(a):
                fills.setdefault(a, []).extend(back(p) for p in P)
        if S.get(s):
            rims.setdefault(s, []).extend(P)
    out, order = [], lambda d: sorted(d, key=lambda k: int(k) if k.isdigit() else 0)
    for k in order(fills):
        L, bad = loops(fills[k])
        if bad:
            notes["fonds mal fermés, refermés d'un trait droit"] += 1
        subs = [(True, P) for _z, P in outline(L)]
        q = make(name, subs, F[k], image, notes) if subs else None
        out += [q] if q is not None else []
    for k in order(rims):
        subs = outline(lines(rims[k]))
        if subs:
            out.append(Shape(name, subs, None, **S[k]))
    return out


def primitive(e, name, image, notes):
    x, y, w, h = num(e, "x"), num(e, "y"), max(0.0, num(e, "objectWidth")), max(0.0, num(e, "objectHeight"))
    P = Path()
    if e.tag == "DOMOvalObject":
        a, b, hole = num(e, "startAngle") % 360, num(e, "endAngle") % 360, max(0.0, min(99.0, num(e, "innerRadius"))) / 100
        cx, cy, rx, ry = x + w / 2, y + h / 2, w / 2, h / 2
        if a == b:
            P.oval(cx, cy, rx, ry)
            if hole:
                P.oval(cx, cy, rx * hole, ry * hole)
        else:                                           # une part, comme un camembert
            turn = (b - a) % 360
            at = lambda t, k: (cx + rx * k * math.cos(math.radians(t)), cy + ry * k * math.sin(math.radians(t)))
            P.move(*at(a, 1))
            P.arc(rx, ry, 0, turn > 180, True, *at(b, 1))
            if hole:
                P.line(*at(b, hole))
                P.arc(rx * hole, ry * hole, 0, turn > 180, False, *at(a, hole))
            else:
                P.line(cx, cy)
            P.close()
    else:
        R = [max(0.0, num(e, k)) for k in ("topLeftRadius", "topRightRadius", "bottomLeftRadius", "bottomRightRadius")]
        if max(R) - min(R) > .01:
            notes["rectangles aux coins différents, arrondis pareil partout"] += 1
        P.rect(x, y, w, h, sum(R) / 4, sum(R) / 4)
    subs, out = P.done(), []
    if not subs:
        return []
    c = paint(e.find("fill"), notes)
    if c:
        q = make(name, subs, c, image, notes)
        out += [q] if q is not None else []
    s = stroke(e.find("stroke"), notes)
    if s:
        if out and isinstance(out[0], Shape):
            for k, v in s.items():
                setattr(out[0], k, v)
        else:
            out.append(Shape(name, transform(subs, IDENT), None, **s))
    return out


# ---------------------------------------------------------------- un texte
ALIGN = {"center": "middle", "right": "end"}


def text(e, notes):
    """Un bloc de texte : son contenu se retape, dans la police du premier mot"""
    runs = [r for r in inside(e, "textRuns") if r.tag == "DOMTextRun"]
    body = "".join((r.findtext("characters") or "") for r in runs).replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")
    if not body.strip():
        return None
    A = [a for r in runs for a in inside(r, "textAttrs") if a.tag == "DOMTextAttrs"]
    a = A[0] if A else e
    if len({(q.get("face"), q.get("size"), q.get("fillColor")) for q in A}) > 1:
        notes["textes à plusieurs styles, ramenés au premier"] += 1
    face, size = a.get("face", ""), num(a, "size", 12.0)
    family, _dash, style = face.partition("-")
    family = re.sub(r"(MT|PS)+$", "", family)
    family = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", family)
    side = ALIGN.get(a.get("alignment"), "start")
    x = num(e, "left") + num(e, "width") * {"start": 0, "middle": .5, "end": 1}[side]
    y = num(e, "top") + size * .92                      # la ligne de base, sous le haut du bloc
    return Words("", body, mul(matrix(e), (1, 0, 0, 1, x, y)), size, rgb(a.get("fillColor", "#000000")), family, "bold" in style.lower() or a.get("bold") == "true", "ital" in style.lower() or "obli" in style.lower(), side, max(0.0, min(1.0, num(a, "alpha", 1.0))))
