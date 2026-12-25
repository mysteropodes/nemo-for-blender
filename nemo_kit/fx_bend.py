"""Déformer, courber, plier : la géométrie des effets arrivés avec la 0.8."""
import math
from .fx_plus import FOLD, N, TAU, choices, dist, turned, u, xy


# ---------------------------------------------------------------- géométrie
def deform(*a):
    from .fx_geo import deform as plain
    return plain(*a)


def box(net, geo, how):
    """→ centre x, centre y, demi-largeur, demi-hauteur de ce qui se déforme"""
    if getattr(how, "frame", None):
        w, h, x, y = how.frame
        return (N(net, x), N(net, y), N(net, w / 2), N(net, h / 2))
    b = net("GeometryNodeBoundBox", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]}).outputs
    (x0, y0), (x1, y1) = xy(net, b["Min"]), xy(net, b["Max"])
    return (x0 + x1) * .5, (y0 + y1) * .5, ((x1 - x0) * .5).least(1e-4), ((y1 - y0) * .5).least(1e-4)


def transfo(net, geo, I, how=None):
    ax, ay = u(net, I, "Ancre X"), -u(net, I, "Ancre Y")

    def off(p):
        x, y = xy(net, p)
        X, Y = (x - ax) * N(net, I["Échelle en largeur"]) * .01, (ay - y) * N(net, I["Échelle en hauteur"]) * .01      # y vers le bas
        t = N(net, I["Axe d'inclinaison"]).rad()
        X, Y = turned(X, Y, -t)
        X, Y = turned(X - Y * N(net, I["Inclinaison"]).rad().op("TANGENT"), Y, t)
        X, Y = turned(X, Y, N(net, I["Rotation"]).rad())
        return net.xyz((X + ax + u(net, I, "Position X") - x).v, (ay - Y - u(net, I, "Position Y") - y).v)
    return (how or deform)(net, geo, I["Matière"], off)


def bend(net, geo, I, how=None):
    """Entre les deux points, le calque suit un arc ; après le second, il continue tout droit"""
    sx, sy, ex, ey = u(net, I, "Début X"), -u(net, I, "Début Y"), u(net, I, "Fin X"), -u(net, I, "Fin Y")
    L = dist(ex - sx, ey - sy).least(1e-3)
    ax, ay = (ex - sx) / L, (ey - sy) / L
    a = N(net, I["Courbure"]).rad()
    a = a + abs(a).under(1e-3) * 2e-3

    def off(p):
        x, y = xy(net, p)
        X, Y = x - sx, y - sy
        t, n = X * ax + Y * ay, X * ay - Y * ax         # n : à droite de l'axe
        k = t.least(0).most(L)
        f = a * k / L
        c, s, r = f.cos(), f.sin(), L / a
        T, M = r * s - n * s + (t - k) * c, r * (1 - c) + n * c + (t - k) * s
        return net.xyz((sx + ax * T + ay * M - x).v, (sy + ay * T - ax * M - y).v)
    return (how or deform)(net, geo, I["Matière"], off)


def polar(back):
    def body(net, geo, I, how=None):
        cx, cy, a, b = box(net, geo, how)
        k = N(net, I["Enroulement"]) * .01

        def off(p):
            x, y = xy(net, p)
            if back:
                R = a.least(b)
                X, Y = x - cx, y - cy
                nx, ny = cx + (((-X).op("ARCTAN2", Y) / TAU).fract() - .5) * R * math.pi, cy + R * .5 - dist(X, Y)
            else:                                       # le tour a la longueur du calque : un texte garde sa taille
                R = (a / math.pi + b).least(b * 2)
                t, r = (x - cx + a) / a * math.pi, R - (y - cy + b)
                nx, ny = cx - r * t.sin(), cy + r * t.cos()
            return net.xyz(((nx - x) * k).v, ((ny - y) * k).v)
        return (how or deform)(net, geo, I["Matière"], off)
    return body


def _arc(U, V, a, b, k):
    t = k * math.pi / 2
    t = t + abs(t).under(1e-3) * 2e-3
    r, f = (a / abs(t)).least(b) * t.op("SIGN"), U * t      # le milieu garde sa longueur, sauf si le petit côté devait passer derrière le centre
    return (r + V * b) * f.sin() - U * a, (r + V * b) * f.cos() - r - V * b


def _twist(U, V, a, b, k):
    t = k * math.pi * (1 - (U * U + V * V).root().most(1)) ** 1.5
    x, y = U * a, V * b
    return x * t.cos() + y * t.sin() - x, y * t.cos() - x * t.sin() - y


def _fish(U, V, a, b, k):
    s = k * (1 - (U * U + V * V).most(1)) * .75
    return U * a * s, V * b * s


# U, V : de -1 à 1 dans le cadre, V vers le haut ; a, b : ses demi-côtés ; k : l'inflexion → décalage
_hump = lambda U: 1 - U * U
STYLES = (
    ("Arc", _arc),
    ("Arc en bas", lambda U, V, a, b, k: (None, -k * b * _hump(U) * (1 - V) * .5)),
    ("Arc en haut", lambda U, V, a, b, k: (None, k * b * _hump(U) * (1 + V) * .5)),
    ("Arche", lambda U, V, a, b, k: (None, k * b * (_hump(U) - .5) * 1.4)),
    ("Renflement", lambda U, V, a, b, k: (None, k * b * V * _hump(U))),
    ("Coquille en bas", lambda U, V, a, b, k: (k * a * U * (1 - V) * .3, -k * b * _hump(U) * (1 - V) * .4)),
    ("Coquille en haut", lambda U, V, a, b, k: (k * a * U * (1 + V) * .3, k * b * _hump(U) * (1 + V) * .4)),
    ("Drapeau", lambda U, V, a, b, k: (None, k * b * (U * math.pi).sin())),
    ("Vague", lambda U, V, a, b, k: (None, k * b * (U * math.pi).sin() * _hump(V))),
    ("Poisson", lambda U, V, a, b, k: (None, -k * b * V * (U * math.pi).sin() * .8)),
    ("Montée", lambda U, V, a, b, k: (None, k * b * (U * math.pi / 2).sin())),
    ("Œil de poisson", _fish),
    ("Gonflé", lambda U, V, a, b, k: (k * a * U * _hump(V) * .5, k * b * V * _hump(U) * .5)),
    ("Pressé", lambda U, V, a, b, k: (-k * a * U * _hump(V) * .5, k * b * V * _hump(U) * .5)),
    ("Torsion", _twist))


def warp(style, side):
    how_, name = STYLES[style][1], STYLES[style][0]

    def body(net, geo, I, how=None):
        cx, cy, a, b = box(net, geo, how)
        k, dh, dv = (N(net, I[n]) * .01 for n in ("Inflexion", "Distorsion horizontale", "Distorsion verticale"))

        def off(p):
            x, y = xy(net, p)
            U, V = (x - cx) / a, (y - cy) / b
            X, Y = how_(V, U, b, a, k) if side else how_(U, V, a, b, k)
            X, Y = (Y, X) if side else (X, Y)
            zero = N(net, 0.0)
            X, Y = X if X is not None else zero, Y if Y is not None else zero
            X, Y = U * a + X, V * b + Y
            return net.xyz((X * (1 - dv * V) + cx - x).v, (Y * (1 + dh * U) + cy - y).v)
        return (how or deform)(net, geo, I["Matière"], off)
    return body, f" ({name}{', debout' if side else ''})"


# les douze points du cadre dans l'ordre où on en fait le tour : (réglage, nom, largeur, hauteur), 0 en bas à gauche
EDGES = (("hg", "Haut gauche", 0, 1), ("h1", "Haut, poignée gauche", 1 / 3, 1), ("h2", "Haut, poignée droite", 2 / 3, 1), ("hd", "Haut droite", 1, 1), ("d1", "Droite, poignée haute", 1, 2 / 3), ("d2", "Droite, poignée basse", 1, 1 / 3),
         ("bd", "Bas droite", 1, 0), ("b2", "Bas, poignée droite", 2 / 3, 0), ("b1", "Bas, poignée gauche", 1 / 3, 0), ("bg", "Bas gauche", 0, 0), ("g2", "Gauche, poignée basse", 0, 1 / 3), ("g1", "Gauche, poignée haute", 0, 2 / 3))


def bezier(net, geo, I, how=None):
    """Quatre bords en courbes de Bézier, l'intérieur les suit (surface de Coons). Tout se calcule en décalages : au repos, rien ne bouge"""
    cx, cy, a, b = box(net, geo, how)
    P = {k: (u(net, I, n + " X"), -u(net, I, n + " Y")) for k, n, _x, _y in EDGES}

    def off(p):
        x, y = xy(net, p)
        U, V = (x - cx) / a * .5 + .5, (y - cy) / b * .5 + .5

        def curve(t):
            s = 1 - t
            w = s * s * s, s * s * t * 3, s * t * t * 3, t * t * t
            return lambda names, j: sum((w[k] * P[n][j] for k, n in enumerate(names)), N(net, 0.0))
        along, up = curve(U), curve(V)

        def one(j):
            edges = along(("bg", "b1", "b2", "bd"), j) * (1 - V) + along(("hg", "h1", "h2", "hd"), j) * V + up(("bg", "g2", "g1", "hg"), j) * (1 - U) + up(("bd", "d2", "d1", "hd"), j) * U
            return edges - (P["bg"][j] * (1 - U) + P["bd"][j] * U) * (1 - V) - (P["hg"][j] * (1 - U) + P["hd"][j] * U) * V
        return net.xyz(one(0).v, one(1).v)
    return (how or deform)(net, geo, I["Matière"], off)


def filled(net, geo, mat):
    """Tout en surfaces réelles"""
    from .fx_geo import join
    sep = net("GeometryNodeSeparateComponents", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]})
    return join(net, net("GeometryNodeSetMaterial", {"Geometry": net("GeometryNodeFillCurve", {0: sep.outputs["Curve"]}).outputs[0], "Material": mat}).outputs[0], sep.outputs["Mesh"])


def keep(net, geo, name, v, kind):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type=kind, domain="POINT").outputs[0]


def mirror(i):
    """La forme et son reflet : la matière ne montre de chacun que son côté"""
    def body(net, geo, I):
        from .fx_geo import join, position
        x, y = xy(net, position(net))
        t = N(net, I["Angle"]).rad()
        c, s = t.cos(), -t.sin()
        d = (x - u(net, I, "Centre X")) * c + (y + u(net, I, "Centre Y")) * s
        geo = keep(net, filled(net, geo, I["Matière"]), f"ak_cote{i}", (-d).v, "FLOAT")
        return join(net, geo, net("GeometryNodeSetPosition", {0: geo, "Offset": net.xyz((d * c * -2).v, (d * s * -2).v)}).outputs[0])
    return body


def kaleido(i):
    def body(net, geo, I):
        from .fx_geo import position
        cx, cy = u(net, I, "Centre X"), -u(net, I, "Centre Y")
        x, y = xy(net, position(net))
        X, Y = turned(x - cx, cy - y, -N(net, I["Rotation"]).rad())
        q = net.xyz(X.v, Y.v)
        k = N(net, I["Échelle"]) * .01
        geo = keep(net, filled(net, geo, I["Matière"]), f"ak_part{i}", q, "FLOAT_VECTOR")
        q = net("GeometryNodeInputNamedAttribute", {"Name": f"ak_part{i}"}, data_type="FLOAT_VECTOR").outputs["Attribute"]
        geo = net("GeometryNodeSetPosition", {0: geo, "Position": net.vec("MULTIPLY", q, net.xyz(k.v, (-k).v, 0.0))}).outputs[0]
        n = N(net, I["Branches"]).round().least(1)
        dup = net("GeometryNodeDuplicateElements", {0: net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0]}, domain="INSTANCE")
        net.put(dup.inputs["Amount"], (n * 2).v)
        j = N(net, dup.outputs["Duplicate Index"])
        out = net("GeometryNodeScaleInstances", {0: dup.outputs[0], "Scale": net.xyz(1.0, (1 - (j % 2).round() * 2).v, 1.0), "Local Space": False}).outputs[0]
        out = net("GeometryNodeRotateInstances", {0: out, "Rotation": net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, ((j / 2 + .01).floor() * TAU / n).v)}).outputs[0], "Local Space": False}).outputs[0]
        out = net("GeometryNodeTranslateInstances", {0: out, "Translation": net.xyz(cx.v, cy.v), "Local Space": False}).outputs[0]
        return net("GeometryNodeRealizeInstances", {0: out}).outputs[0]
    return body


def left(net, sort):
    """Ce que la matière garde d'un reflet ou d'un kaléidoscope posé sur une forme"""
    from .fx_pile import prop
    from .fx_noeuds import attr
    read = lambda n: net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=n).outputs
    if sort.startswith("mirror"):
        return N(net, read("ak_cote" + sort[6:])["Fac"]).over(-1e-4).v
    x, y = xy(net, read("ak_part" + sort[7:])["Vector"])
    a = y.op("ARCTAN2", x)
    return (a.over(-.0015) * a.under(math.pi / N(net, attr(net, prop(int(sort[7:]), "branches"))).round().least(1) + .0015)).v


BODY = {"transfo": transfo, "bend": bend, "bezier": bezier, "warp": None, "polar": None, "mirror": None, "kaleido": None}


def recipe(o, i, kind, body, name):
    """→ (corps, nom du groupe) : un groupe par style, puisque les nœuds y sont différents"""
    c = choices(o, i, kind)
    if kind == "warp":
        body, more = warp(c["style"], c["axe"])
        return body, name + more
    if kind == "polar":
        return polar(c["sens"]), name + " (retour)" * c["sens"]
    if kind in FOLD:
        return {"mirror": mirror, "kaleido": kaleido}[kind](i), f"{name} {i}"
    return body, name
