"""Forme réglable : rectangle, ellipse, polygone ou étoile dont la taille, les branches et les arrondis restent des réglages, avec des clés.
Le dessin d'origine reste dans le calque ; il ne donne plus que le centre."""
import math
from . import fx_pile
from .comp import PX

KINDS = RECT, ELLIPSE, POLYGON, STAR = range(4)
ROUND = .5522847498                                     # poignée d'un quart de cercle
KEYS = ("genre", "largeur", "hauteur", "branches", "creux", "rond", "rondi", "rot")


def values(o, i):
    from .fx_table import FX
    return {q[0]: float(o.get(fx_pile.prop(i, q[0]), q[3])) for q in FX["forme"][3]}


def count(kind, n):
    n = int(max(3, min(100, n)) + .5)
    return 4 if kind in (RECT, ELLIPSE) else n if kind == POLYGON else n * 2


def outline(v):
    """[(point, poignée gauche, poignée droite)] en pixels autour du centre, y vers le haut. Le même calcul que body, pour en refaire un tracé"""
    kind = int(v["genre"])
    n, out = count(kind, v["branches"]), []
    cr, sr = math.cos(-math.radians(v["rot"])), math.sin(-math.radians(v["rot"]))
    for k in range(n):
        t, r, h, way = angle(kind, k, n), 1.0, 0.0, -1.0
        if kind == RECT:
            r = math.sqrt(2)
        elif kind == ELLIPSE:
            h, way = ROUND, 1.0
        else:
            dent = kind == STAR and k % 2
            r = v["creux"] / 100 if dent else 1.0
            h = 2 * math.pi * r / (4 * (n / 2 if kind == STAR else n)) * v["rondi" if dent else "rond"] / 100
        P = []
        for s in (0, -1, 1):
            x, y = r * math.cos(t) - s * way * h * math.sin(t), r * math.sin(t) + s * way * h * math.cos(t)
            x, y = x * v["largeur"] / 2, y * v["hauteur"] / 2
            P.append((x * cr - y * sr, x * sr + y * cr))
        out.append(tuple(P))
    return out


def angle(kind, k, n):
    if kind == RECT:
        return math.pi * (.25 + .5 * k)
    if kind == ELLIPSE:
        return math.pi * .5 * k
    return math.pi * (.5 - 2 * k / n)


def body(kind):
    def run(net, geo, I, letters=False):
        from .fx_path import remake
        return remake(net, geo, I, letters, lambda curves, _solid: draw(net, curves, kind, I))
    return run


def draw(net, curves, kind, I):
    from .fx_geo import position
    from .fx_plus import N
    val = lambda k: N(net, I[k])
    one, i = N(net, 1.0), N(net, net("GeometryNodeInputIndex").outputs[0])
    if kind in (RECT, ELLIPSE):
        n = one * 4
        t, r, h, way = (i * .5 + (.25 if kind == RECT else 0)) * math.pi, one * (math.sqrt(2) if kind == RECT else 1), one * (0 if kind == RECT else ROUND), 1
    else:
        m = (val("Branches").least(3).most(100) + .5).floor()
        n, way = m * 2 if kind == STAR else m, -1
        t, r, soft = (.5 - i * 2 / n) * math.pi, one, val("Arrondi des pointes")
        if kind == STAR:
            dent = i % 2
            r = 1 + dent * (val("Rayon intérieur") * .01 - 1)
            soft = soft + dent * (val("Arrondi des creux") - soft)
        h = r * soft * (.01 * 2 * math.pi / 4) / m
    c, s = t.cos(), t.sin()
    a = (-val("Rotation")).rad()
    ca, sa, w, z = a.cos(), a.sin(), val("Largeur") * (.5 / PX), val("Hauteur") * (.5 / PX)
    centre = net("GeometryNodeAttributeStatistic", {0: curves, "Attribute": position(net)}, data_type="FLOAT_VECTOR", domain="POINT").outputs["Mean"]

    def at(side):
        x, y = (r * c - s * h * (side * way)) * w, (r * s + c * h * (side * way)) * z
        return net.vec("ADD", centre, net.xyz((x * ca - y * sa).v, (x * sa + y * ca).v, 0.0))
    out = net("GeometryNodeCurvePrimitiveCircle", {"Resolution": (n + .1).v, "Radius": 1.0}, mode="RADIUS").outputs[0]
    out = net("GeometryNodeCurveSplineType", {0: out}, spline_type="BEZIER").outputs[0]
    out = net("GeometryNodeCurveSetHandles", {0: out}, handle_type="FREE", mode={"LEFT", "RIGHT"}).outputs[0]
    out = net("GeometryNodeSetPosition", {0: out, "Position": at(0)}).outputs[0]
    for mode, side in (("LEFT", -1), ("RIGHT", 1)):
        out = net("GeometryNodeSetCurveHandlePositions", {0: out, "Position": at(side)}, mode=mode).outputs[0]
    fine = net("GeometryNodeSetSplineResolution", {0: out, "Resolution": 24})
    return fine.outputs[0]


def crosses(v):
    """Le tracé se recoupe-t-il ? Blender remplit mal un tracé qui se croise ; l'effet, lui, y arrive. Trois pointes suffisent : les autres sont pareilles"""
    P = outline({**v, "rot": 0.0})
    P, L = (P + P)[:7], []
    if v["genre"] == STAR and v["creux"] < 1:
        return True
    for (a, _l, b), (d, c, _r) in zip(P, P[1:]):
        for n in range(10):
            t, u = n / 10, 1 - n / 10
            L.append(tuple(u ** 3 * a[k] + 3 * u * u * t * b[k] + 3 * u * t * t * c[k] + t ** 3 * d[k] for k in (0, 1)))
    side = lambda a, b, p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    S = list(zip(L, L[1:]))
    return any(side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0 for i, (a, b) in enumerate(S) for c, d in S[i + 2:])


# ---------------------------------------------------------------- d'après le dessin
def drawn(o):
    """Les points du tracé autour de leur milieu, en pixels, ou None si ce n'est pas une seule forme fermée"""
    S = o.data.splines if o.type == "CURVE" else ()
    if len(S) != 1 or S[0].type != "BEZIER" or not S[0].use_cyclic_u or not 3 <= len(S[0].bezier_points) <= 200:
        return None
    P = [[(q.x * PX, q.y * PX) for q in (p.co, p.handle_left, p.handle_right)] for p in S[0].bezier_points]
    cx, cy = (sum(p[0][k] for p in P) / len(P) for k in (0, 1))
    return [[(x - cx, y - cy) for x, y in p] for p in P]


def read(o):
    """Les réglages qui redonnent exactement ce tracé, ou None : une forme retouchée à la plume n'en a pas"""
    P = drawn(o)
    if not P:
        return None
    n = len(P)
    w, h = (2 * max(abs(p[0][k]) for p in P) for k in (0, 1))
    if min(w, h) < .01:
        return None
    base = {"genre": 0, "largeur": w, "hauteur": h, "branches": 5, "creux": 45.0, "rond": 0.0, "rondi": 0.0, "rot": 0.0}
    tries = [{**base, "genre": k} for k in (RECT, ELLIPSE)] if n == 4 else []
    def soft(k, m, w, h):
        """L'arrondi du point k, d'après la longueur de ses poignées"""
        (x, y), _l, (a, b) = P[k]
        r = math.hypot(x / w, y / h) * 2
        way = 1 if (a - x) * y / h - (b - y) * x / w >= -1e-9 else -1       # une poignée repliée : arrondi négatif
        return way * math.hypot((a - x) / w, (b - y) / h) * 2 / max(r, 1e-6) * 2 * m / math.pi * 100

    side = lambda m: max(abs(math.sin(2 * math.pi * k / m)) for k in range(m))
    top = 2 * P[0][0][1]
    if top > 0:
        tries.append({**base, "genre": POLYGON, "branches": n, "largeur": w / side(n), "hauteur": top, "rond": soft(0, n, w / side(n), top)})
        if n >= 6 and n % 2 == 0 and abs(P[n // 2][0][1]) > 0:
            m = n // 2
            dent = math.hypot(P[1][0][0] / (w / side(m) / 2), P[1][0][1] / (top / 2))
            tries.append({**base, "genre": STAR, "branches": m, "largeur": w / side(m), "hauteur": top, "creux": dent * 100, "rond": soft(0, m, w / side(m), top), "rondi": soft(1, m, w / side(m), top)})
    near = max(w, h) * 2e-4 + .02
    for v in tries:
        if all(math.dist(a, b) < near for p, q in zip(P, outline(v)) for a, b in zip(p, q)):
            return v
    return None


def start(o, i):
    """L'effet part de la forme telle qu'elle est ; un tracé quelconque devient une étoile de même taille"""
    v = read(o)
    if v is None:
        from .fx_cadre import frame
        x0, y0, x1, y1 = (q * PX for q in frame(o))
        v = {"genre": STAR, "largeur": x1 - x0, "hauteur": y1 - y0}
    for k, x in v.items():
        o[fx_pile.prop(i, k)] = round(float(x), 3)


def of(o):
    """[numéro, sorte, actif] de la forme réglable du calque, ou None"""
    return next((s for s in fx_pile.stack(o) if s[1] == "forme"), None)


def idle(key, get):
    """Ce réglage ne sert pas à ce genre de forme"""
    kind = int(get("genre", STAR))
    return key in {"branches", "rond"} and kind < POLYGON or key in {"creux", "rondi"} and kind != STAR
