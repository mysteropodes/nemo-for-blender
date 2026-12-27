"""Ce que dit un document Figma, sans rien de Blender : cadres, géométrie, dégradés, images posées dans leur boîte, contours.
Un nœud est un dictionnaire tel que Figma le donne, avec sa géométrie. Unités : pixels du cadre, Y vers le bas."""
import math
import re
import struct
import urllib.parse
from .shapes2d import IDENT, Grad, Path, at, bounds, inverse, mul, to_linear, transform
from .svg_lu import path

BOXES = {"FRAME", "GROUP", "SECTION", "COMPONENT", "COMPONENT_SET", "INSTANCE", "TRANSFORM_GROUP", "SLIDE"}
DRAWN = {"RECTANGLE", "ELLIPSE", "VECTOR", "BOOLEAN_OPERATION", "STAR", "REGULAR_POLYGON", "LINE", "TEXT_PATH"}
SHEETS = {"FRAME", "COMPONENT", "INSTANCE"}             # ce qui fait une compo à soi seul
BIG = 16384                                             # au-delà, un cadre est un mur de planches, pas une image
CAPS = {"ROUND": 0, "SQUARE": 2}
JOINS = {"ROUND": 0, "BEVEL": 2}
MODES = {"LINEAR_DODGE": "ADD"}


def seen(L):
    return [q for q in L or [] if q.get("visible", True)]


def size(n):
    s, b = n.get("size"), n.get("absoluteBoundingBox") or {}
    return (float(s["x"]), float(s["y"])) if s else (float(b.get("width") or 0), float(b.get("height") or 0))


def matrix(m):
    return (m[0][0], m[1][0], m[0][1], m[1][1], m[0][2], m[1][2]) if m else IDENT


def rgb(c, k=1.0):
    return (c.get("r", 0.0), c.get("g", 0.0), c.get("b", 0.0)), c.get("a", 1.0) * k


def mode(n):
    k = n.get("blendMode") or "NORMAL"
    return "NORMAL" if k == "PASS_THROUGH" else MODES.get(k, k)


# ---------------------------------------------------------------- cadres
def find(n, ident):
    todo = [n]
    while todo:
        q = todo.pop()
        if q.get("id") == ident:
            return q
        todo += q.get("children") or []
    return None


def sheets(n):
    """Les cadres d'une page, d'une section ou d'un mur de planches ; sinon le nœud lui-même"""
    kids = [c for c in seen(n.get("children")) if c.get("type") in SHEETS | {"SECTION"}]
    wall = n.get("type") in {"DOCUMENT", "CANVAS", "SECTION"}
    if n.get("type") == "DOCUMENT":
        return [f for c in n.get("children") or [] for f in sheets(c)]
    if wall or max(size(n)) > BIG and kids:
        return [f for c in kids for f in (sheets(c) if c["type"] == "SECTION" or max(size(c)) > BIG else [c])]
    return [n]


def pictures(n):
    """Les images dont un nœud a besoin"""
    out, todo = {}, [n]
    while todo:
        q = todo.pop()
        for p in seen(q.get("fills")) + seen(q.get("strokes")):
            if p.get("type") == "IMAGE" and p.get("imageRef"):
                out[p["imageRef"]] = True
        todo += seen(q.get("children"))
    return list(out)


# ---------------------------------------------------------------- géométrie
def outlines(L, m):
    """fillGeometry ou strokeGeometry → {(règle, numéro de la couleur à part): tracés}"""
    out = {}
    for g in L or []:
        k = "evenodd" if g.get("windingRule") == "EVENODD" else "nonzero", g.get("overrideID") or g.get("overrideId") or 0
        out.setdefault(k, []).extend(path(g.get("path") or "", m))
    return {k: v for k, v in out.items() if v}


def box(n, m, inset=0.0):
    """Le rectangle du nœud, ses coins arrondis compris, rentré de `inset`"""
    w, h = size(n)
    r = n.get("rectangleCornerRadii") or [n.get("cornerRadius") or 0.0] * 4
    k = min(1.0, *(s / max(a + b, 1e-9) for s, a, b in ((w, r[0], r[1]), (w, r[3], r[2]), (h, r[0], r[3]), (h, r[1], r[2]))))      # deux coins trop grands se partagent le côté
    r = [max(0.0, q * k - inset) if q else 0.0 for q in r]
    P, x0, y0, x1, y1 = Path(m), inset, inset, w - inset, h - inset
    if x1 <= x0 or y1 <= y0:
        return []
    if len(set(r)) == 1:
        P.rect(x0, y0, x1 - x0, y1 - y0, r[0], r[0])
        return P.done()
    a, b, c, d = r
    P.move(x0 + a, y0)
    for (x, y), q, (u, v) in (((x1 - b, y0), b, (x1, y0 + b)), ((x1, y1 - c), c, (x1 - c, y1)), ((x0 + d, y1), d, (x0, y1 - d)), ((x0, y0 + a), a, (x0 + a, y0))):
        P.line(x, y)
        if q:
            P.arc(q, q, 0, False, True, u, v)
    P.close()
    return P.done()


def whole(n):
    """Une ellipse entière, ni part ni anneau"""
    a = n.get("arcData") or {}
    return n.get("type") == "ELLIPSE" and abs(abs(a.get("endingAngle", 2 * math.pi) - a.get("startingAngle", 0.0)) - 2 * math.pi) < 1e-3 and not a.get("innerRadius")


def shifted(n, m, w):
    """Le milieu d'un contour intérieur ou extérieur, pour un rectangle ou une ellipse : il reste un vrai contour, réglable. None pour les autres formes"""
    d = {"INSIDE": w / 2, "OUTSIDE": -w / 2}.get(n.get("strokeAlign"), 0.0)
    if n.get("type") == "RECTANGLE" or n.get("type") in BOXES:
        return box(n, m, d)
    if whole(n):
        P, (a, b) = Path(m), size(n)
        if a / 2 <= d or b / 2 <= d:
            return None
        P.oval(a / 2, b / 2, a / 2 - d, b / 2 - d)
        return P.done()
    return None


def chains(net):
    """Le réseau d'un vecteur → [(fermé, [segments dans l'ordre])], ou None s'il a des embranchements"""
    segs, links = net.get("segments") or [], {}
    for i, s in enumerate(segs):
        for v in (s["start"], s["end"]):
            links.setdefault(v, []).append(i)
    if not segs or any(len(L) > 2 for L in links.values()):
        return None
    left, out = set(range(len(segs))), []
    for v in sorted(links, key=lambda v: len(links[v])):        # les bouts d'abord, puis les boucles
        i = next((i for i in links[v] if i in left), None)
        if i is None:
            continue
        here, run = v, []
        while i is not None:
            left.discard(i)
            s = segs[i]
            ahead = s["start"] == here
            run.append((s, ahead))
            here = s["end"] if ahead else s["start"]
            i = next((j for j in links[here] if j in left), None)
        out.append((here == v, run))
    return out


def thread(n, m):
    """Le fil d'un vecteur ouvert : le milieu de son trait. None quand il ne retombe pas sur le contour que Figma a calculé"""
    net, w = n.get("vectorNetwork") or {}, n.get("strokeWeight") or 0.0
    C = chains(net)
    if not C or n.get("strokeAlign") != "CENTER":
        return None
    V, P = [(v["position"]["x"], v["position"]["y"]) for v in net["vertices"]], Path()
    for closed, run in C:
        s, ahead = run[0]
        P.move(*V[s["start" if ahead else "end"]])
        for s, ahead in run:
            a, b, t, u = (s["start"], s["end"], s["startTangent"], s["endTangent"]) if ahead else (s["end"], s["start"], s["endTangent"], s["startTangent"])
            (x0, y0), (x1, y1) = V[a], V[b]
            if t["x"] or t["y"] or u["x"] or u["y"]:
                P.curve(x0 + t["x"], y0 + t["y"], x1 + u["x"], y1 + u["y"], x1, y1)
            else:
                P.line(x1, y1)
        P.close() if closed else P.end()
    S, real = P.done(), [q for L in outlines(n.get("strokeGeometry"), IDENT).values() for q in L]
    if not S or not real:
        return None
    (x0, y0, x1, y1), (u0, v0, u1, v1), (a, b) = bounds(S), bounds(real), size(n)
    kx, ky = a / (x1 - x0) if x1 - x0 > 1e-6 and a else 1.0, b / (y1 - y0) if y1 - y0 > 1e-6 and b else 1.0      # le réseau garde la taille d'origine du dessin
    S = transform(S, (kx, 0, 0, ky, (u0 + u1) / 2 - kx * (x0 + x1) / 2, (v0 + v1) / 2 - ky * (y0 + y1) / 2))
    x0, y0, x1, y1 = bounds(S)
    e = w * (1 if n.get("strokeCap") in CAPS or n.get("strokeJoin", "MITER") == "MITER" else .6) + 1.0
    if u0 > x0 + 1 or v0 > y0 + 1 or u1 < x1 - 1 or v1 < y1 - 1 or x0 - u0 > e or y0 - v0 > e:
        return None
    return transform(S, m)


# ---------------------------------------------------------------- peintures
def grad(p, n, m):
    """Dégradé linéaire ou radial → Grad, ou None"""
    H, (w, h) = p.get("gradientHandlePositions") or [], size(n)
    stops = sorted((min(1.0, max(0.0, s["position"])), *rgb(s["color"])) for s in p.get("gradientStops") or [])
    if len(H) < 3 or not stops:
        return None
    (ox, oy), (ax, ay), (bx, by) = ((q["x"] * w, q["y"] * h) for q in H[:3])
    f = ax - ox, ay - oy, bx - ox, by - oy, ox, oy
    if inverse(f) is None:
        f = ax - ox, ay - oy, oy - ay, ax - ox, ox, oy
    return Grad(p["type"] != "GRADIENT_LINEAR", stops, mul(m, f)) if inverse(f) else None


def painted(p, n, most=512):
    """Dégradé en cône ou en losange, que nos matières n'ont pas → image hauteur × largeur × 4, de la taille de la boîte"""
    import numpy as np
    g, (w, h) = grad(p, n, IDENT), size(n)
    if g is None or min(w, h) <= 0:
        return None
    k = min(2.0, most / max(w, h))
    W, H, i = max(2, round(w * k)), max(2, round(h * k)), inverse(g.m)
    y, x = np.mgrid[0:H, 0:W]
    x, y = (x + .5) * w / W, (y + .5) * h / H
    u, v = i[0] * x + i[2] * y + i[4], i[1] * x + i[3] * y + i[5]
    t = np.arctan2(v, u) / (2 * np.pi) % 1 if p["type"] == "GRADIENT_ANGULAR" else np.abs(u) + np.abs(v)
    T, C = [s[0] for s in g.stops], [(*s[1], s[2]) for s in g.stops]
    if p["type"] == "GRADIENT_ANGULAR":                  # le cône se referme : la dernière couleur rejoint la première
        T, C = [T[-1] - 1, *T, T[0] + 1], [C[-1], *C, C[0]]
    return (np.stack([np.interp(t, T, [c[j] for c in C]) for j in range(4)], -1) * 255 + .5).astype(np.uint8)


def laid(p, n, W, H):
    """Une image de W × H dans la boîte du nœud → (matrice du carré unité, taille d'un carreau ou None)"""
    w, h = size(n)
    how, T = p.get("scaleMode"), p.get("imageTransform")
    if how == "TILE":
        k = p.get("scalingFactor") or 1.0
        return (W * k, 0, 0, H * k, 0, 0), (W * k, H * k)
    if how == "STRETCH":
        i = inverse(matrix(T)) if T else IDENT
        return mul((w, 0, 0, h, 0, 0), i or IDENT), None
    turn = round((p.get("rotation") or 0) / 90) % 4
    a, b = (H, W) if turn % 2 else (W, H)
    k = (min if how == "FIT" else max)(w / a, h / b)
    a, b = a * k, b * k
    x, y = (w - a) / 2, (h - b) / 2
    return ((a, 0, 0, b, x, y), (0, b, -a, 0, x + a, y), (-a, 0, 0, -b, x + a, y + b), (0, -b, a, 0, x, y + b))[turn], None


def inside(m, n):
    """L'image reste-t-elle dans la boîte ?"""
    (w, h), P = size(n), [at(m, x, y) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
    return all(-.6 <= x <= w + .6 and -.6 <= y <= h + .6 for x, y in P)


def together(drops):
    """Des ombres empilées → une seule qui leur ressemble : même encre, même milieu, même étendue"""
    drops = [q for q in drops if q[4] > 0]
    if len(drops) < 2:
        return drops[0] if drops else None
    total, clear = sum(q[4] for q in drops), 1.0
    mean = lambda f: sum(f(q) * q[4] for q in drops) / total
    x, y = mean(lambda q: q[0]), mean(lambda q: q[1])
    for q in drops:
        clear *= 1 - q[4]
    wide = math.sqrt(mean(lambda q: q[2] ** 2 + ((q[0] - x) ** 2 + (q[1] - y) ** 2) / 2))
    return x, y, wide, tuple(mean(lambda q, i=i: q[3][i]) for i in range(3)), 1 - clear


def matched(c, a, under):
    """Figma mélange les couleurs telles qu'à l'écran, Blender en lumière. L'opacité qui donne ici, sur la couleur `under`, ce que Figma montre avec l'opacité a"""
    if a <= 0 or a >= 1:
        return a
    B, C, T = (to_linear(q) for q in (under, c, tuple(a * p + (1 - a) * q for p, q in zip(c, under))))
    k = sum((p - q) ** 2 for p, q in zip(C, B))
    return min(1.0, max(0.0, sum((t - q) * (p - q) for t, p, q in zip(T, C, B)) / k)) if k > 1e-3 else a


# ---------------------------------------------------------------- textes
SPACED = {"lineHeightPx", "lineHeightPercent", "lineHeightPercentFontSize", "lineHeightUnit", "inheritFillStyleId", "inheritTextStyleId"}


def styles(n):
    """→ (le style qui couvre le plus de lettres, le style de chaque lettre)"""
    base, over, table = n.get("style") or {}, n.get("characterStyleOverrides") or [], n.get("styleOverrideTable") or {}
    fills = {"fills": n.get("fills")}
    every, count = {}, {}
    body = n.get("characters") or ""
    keys = [over[i] if i < len(over) else 0 for i in range(len(body))]
    for c, k in zip(body, keys):
        if k not in every:
            every[k] = {**fills, **base, **(table.get(str(k)) or {})}
        count[k] = count.get(k, 0) + (not c.isspace())
    best = every[max(count, key=count.get)] if count else {**fills, **base}
    return best, [every[k] for k in keys]


def same(a, b):
    return all(a.get(k) == b.get(k) for k in {*a, *b} - SPACED)


def cased(s, how):
    s = s.replace("\u2028", "\n").replace("\r", "")
    return s.upper() if how == "UPPER" else s.lower() if how == "LOWER" else "".join(c.upper() if not i or s[i - 1].isspace() else c for i, c in enumerate(s)) if how == "TITLE" else s


def lines(n, st):
    """Combien de lignes Figma a écrites, d'après la hauteur de l'encre"""
    typed, ink = (n.get("characters") or "").replace("\u2028", "\n").count("\n") + 1, n.get("absoluteRenderBounds")
    lead = st.get("lineHeightPx") or st.get("fontSize", 12) * 1.2
    if n.get("textAutoResize", st.get("textAutoResize")) in {"HEIGHT", "WIDTH_AND_HEIGHT"}:
        return max(typed, round(size(n)[1] / lead))
    m = matrix(n.get("relativeTransform"))
    if not ink or seen(n.get("effects")) or abs(m[1]) > 1e-3:
        return typed
    return max(typed, round((ink["height"] - .8 * st.get("fontSize", 12)) / lead) + 1)


def heights(file):
    """(montée, descente) d'une police, en cadratins : ce que Figma centre dans l'interligne"""
    try:
        with open(file, "rb") as f:
            head = f.read(12)
            if head[:4] == b"ttcf":
                f.seek(struct.unpack(">I", f.read(4))[0])
                head = f.read(12)
            T = {t[:4]: struct.unpack(">I", t[8:12])[0] for t in (f.read(16) for _ in range(min(struct.unpack(">H", head[4:6])[0], 80)))}
            f.seek(T[b"head"] + 18)
            em = struct.unpack(">H", f.read(2))[0]
            f.seek(T[b"hhea"] + 4)
            up, down = struct.unpack(">2h", f.read(4))
        return up / em, -down / em
    except (OSError, KeyError, struct.error, ZeroDivisionError):
        return .95, .25


# ---------------------------------------------------------------- liens
def link(s):
    """Un lien de Figma → (numéro du fichier, numéro du cadre ou « »). ValueError quand ce lien ne mène pas à des planches"""
    u = urllib.parse.urlsplit((s if "//" in s else "https://" + s).strip().strip("<>\"'"))
    host, P = (u.hostname or "").lower(), [p for p in u.path.split("/") if p]
    if host != "figma.com" and not host.endswith(".figma.com") or len(P) < 2:
        raise ValueError("Ce n'est pas un lien de Figma")
    if P[0] not in {"design", "file", "proto"}:
        raise ValueError({"board": "Les tableaux FigJam ne s'importent pas", "slides": "Les présentations Figma Slides ne s'importent pas"}.get(P[0], "Ce lien ne mène pas à un fichier de design"))
    key = P[3] if len(P) > 3 and P[2] == "branch" else P[1]
    node = urllib.parse.parse_qs(u.query).get("node-id", [""])[0].replace("-", ":")
    if not re.fullmatch(r"[A-Za-z0-9]{10,80}", key):
        raise ValueError("Ce lien de Figma est incomplet")
    return key, node if re.fullmatch(r"[A-Za-z0-9:;]{1,200}", node) else ""
