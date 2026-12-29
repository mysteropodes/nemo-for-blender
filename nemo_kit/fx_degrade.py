"""Dégradé à étapes : jusqu'à huit couleurs, en ligne droite ou en cercle, entre deux points qui se tirent dans la vue. Chaque couleur et chaque place a ses clés.
Les couleurs se mélangent telles qu'on les voit, comme dans After et dans un navigateur."""
from . import fx_pile, fx_plus
from .comp import PX
from .fx_plus import N, dist, seen

MOST, EDGE = 8, .08
FIRST = (((.05, .1, 1, 1), 0), ((1, .1, .4, 1), 50), ((1, .75, .15, 1), 100))
COLORS = [f"c{k}" for k in range(1, MOST + 1)]
PLACES = [f"p{k}" for k in range(1, MOST + 1)]


def scatter(net, v, x, y):
    """Le grain → f(part) : chaque point tire au sort s'il est déjà de la couleur suivante, d'après la part qu'elle a à cette place. À fond, il n'y a que des points francs, comme au pulvérisateur ; de loin, c'est le même dégradé"""
    size = v("gpoint").least(.1)
    cran = lambda q: net.math("FLOOR", q.v)
    n = net("ShaderNodeTexWhiteNoise", {"Vector": net.xyz(cran(x / size), cran(y / size), cran(v("gtirage")))}, noise_dimensions="3D").outputs["Value"]
    g = (v("gforce") * .01).least(0).most(.999)
    return lambda f: ((f - N(net, n) * g) / ((g - 1) * -1)).least(0).most(1)


def light(net, src, v, col, x, y, _opt):
    X, Y, ax, ay = x - v("dx"), y - v("dy"), v("fx") - v("dx"), v("fy") - v("dy")
    far = (ax * ax + ay * ay).least(.0001)
    line = (X * ax + Y * ay) / far
    t = line + v("genre").least(0).most(1) * (dist(X, Y) / far.root() - line)
    grain = scatter(net, v, x, y)
    c, soft = seen(net, col("c1")), (v("fondu") * .01).least(0).most(1)
    for k in range(1, MOST):                            # une étape après l'autre : passé sa place, chaque couleur recouvre celle d'avant
        a, b = v(PLACES[k - 1]) * .01, v(PLACES[k]) * .01
        b = b.least(a + .0001)
        f = grain(t.span(b - (b - a) * soft - .00005, b)) * v("n").over(k + .5)
        c = net.mix(f.v, c, seen(net, col(COLORS[k])))
    return net.mix((v("opacite") * .01).v, src, seen(net, c, True))


fx_plus.LIGHTS["degrade"] = light


def box(o, scene=None):
    """Le cadre où s'étend le dégradé, en pixels, y vers le bas : le calque, ou toute la compo pour un calque d'effets"""
    if o.type in {"MESH", "CURVE", "FONT"}:
        from .fx_cadre import frame
        x0, y0, x1, y1 = (v * PX for v in frame(o))
        return x0, -y1, x1, -y0
    from .comp import size_units
    w, h = (v * PX / 2 for v in size_units(scene)) if scene else (200, 100)
    return -w, -h, w, h


def start(o, i, scene=None):
    """Les deux points se posent presque d'un bord à l'autre du calque : pile au bord, ils cacheraient les poignées du cadre"""
    x0, y0, x1, y1 = box(o, scene)
    x0, x1 = x0 + (x1 - x0) * EDGE, x1 - (x1 - x0) * EDGE
    for k, q in (("dx", x0), ("fx", x1), ("dy", (y0 + y1) / 2), ("fy", (y0 + y1) / 2)):
        o[fx_pile.prop(i, k)] = round(float(q), 1)
    write(o, i, [(p, c) for c, p in FIRST])


def read(o, i):
    """[(place de 0 à 100, couleur)], dans l'ordre"""
    n = int(max(2, min(MOST, o.get(fx_pile.prop(i, "n"), 3))))
    return [(float(o.get(fx_pile.prop(i, p), 100)), tuple(o.get(fx_pile.prop(i, c), (1, 1, 1, 1)))) for p, c in zip(PLACES[:n], COLORS[:n])]


def write(o, i, L):
    """Pose les étapes ; celles qui ne servent pas restent sur la dernière. Rend les réglages qui ont changé"""
    L, out = sorted(L, key=lambda q: q[0])[:MOST], []
    full = L + [(100.0, L[-1][1])] * (MOST - len(L))
    for k, v in [("n", float(len(L)))] + [(PLACES[j], float(q[0])) for j, q in enumerate(full)] + [(COLORS[j], tuple(float(z) for z in q[1])) for j, q in enumerate(full)]:
        p, old = fx_pile.prop(i, k), o.get(fx_pile.prop(i, k))
        same = old is not None and (abs(old - v) < 1e-3 if isinstance(v, float) else all(abs(a - b) < 1e-4 for a, b in zip(old, v)))
        if not same:
            o[p] = v
            out.append(k)
    o.update_tag()
    return out


def written(get, base, axis, srgb):
    """Pour les exports. get(réglage) à l'instant, base : la couleur dessous ; axis(f) → le plan de f(x, y) en pixels. → un dégradé de svg_look"""
    n = int(max(2, min(MOST, get("n") + .5)))
    P, C = [get(PLACES[k]) / 100 for k in range(n)], [[srgb(z) for z in tuple(get(COLORS[k]))[:3]] for k in range(n)]
    soft, keep = max(0, min(1, get("fondu") / 100)), 1 - get("opacite") / 100

    def f(t):
        c = C[0]
        for a, b, q in zip(P, P[1:], C[1:]):
            b = max(b, a + 1e-4)
            w = max((b - a) * soft, 1e-5)
            u = max(0, min(1, (t - b + w) / w))
            c = [x + (y - x) * u for x, y in zip(c, q)]
        if keep > 1e-3 and base:
            lin = lambda s: s / 12.92 if s <= .04045 else ((s + .055) / 1.055) ** 2.4
            c = [srgb(lin(x) * (1 - keep) + y * keep) for x, y in zip(c, base)]
        return (*c, 1.0)
    dx, dy, ax, ay = get("dx"), get("dy"), get("fx") - get("dx"), get("fy") - get("dy")
    far = max(ax * ax + ay * ay, 1e-4)
    g = {"f": f, "knots": [z for a, b in zip([0.0] + P, P) for z in ((b,) if soft > .999 else (b - (b - a) * soft - 1e-4, b))], "spread": "pad", "focal": (0, 0), "inner": 0.0}
    if get("genre") > .5:
        r = far ** .5
        return {**g, "uv": [axis(lambda x, y: (x - dx) / r), axis(lambda x, y: (y - dy) / r)]}
    return {**g, "axis": axis(lambda x, y: ((x - dx) * ax + (y - dy) * ay) / far)}
