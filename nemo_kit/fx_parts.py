"""Deux formes à régler : « Camembert » (part, anneau, jauge, morceaux) prend la place du dessin, à sa taille ; « Coins un par un » arrondit chaque angle à son rayon"""
import math
from .fx_geo import join, position, px
from .fx_path import corner_by, remake

ARC, BEND = 72, 10                                      # points sur un grand arc, sur un coin
STEPS = (ARC, BEND, BEND, ARC, BEND, BEND)              # grand arc, deux coins, petit arc, deux coins
PARTS = 200


def camembert(net, geo, I, letters=False):
    return remake(net, geo, I, letters, lambda curves, _solid: pie(net, curves, I))


def pie(net, curves, I):
    from .fx_plus import N
    val, i, turn = lambda k: N(net, I[k]), N(net, net("GeometryNodeInputIndex").outputs[0]), 2 * math.pi
    b = net("GeometryNodeBoundBox", {0: curves}).outputs
    size, mid = net.vec("SUBTRACT", b["Max"], b["Min"]), net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, .5))
    w, h = (N(net, s) * .5 for s in net("ShaderNodeSeparateXYZ", {0: size}).outputs[:2])
    R = w.most(h).least(1e-6)
    many, total = (val("Parts").least(1).most(PARTS) + .5).floor(), sum(STEPS)
    sweep = val("Part du tour").least(0).most(100) * .01
    hole = R * (val("Trou").least(0).most(99.5) * .01)
    gap = many.over(1.5) * val("Écart entre les parts").least(0).rad()
    # chaque part : son début a0 et sa fin a1, dans le sens des aiguilles d'une montre depuis le haut
    k, each = (i / total).floor(), sweep * turn / many
    half = ((each - gap) * .5).least(1e-4)
    axis = N(net, math.pi / 2) - val("Début").rad() - (k + .5) * each
    lone = half.most(math.pi / 2).sin()
    r = N(net, px(net, I["Arrondi"], 0.0)).least(0).most((R - hole) * .4999).most(R * lone / (1 + lone) * .999)
    s = r.most(hole * lone / (1.0002 - lone) * .999)    # au bord du trou ; sans trou, la pointe reste une pointe
    turned = lambda a: a.op("ARCSINE")
    out, into = turned((r / (R - r).least(1e-6)).most(1)), turned((s / (hole + s).least(1e-6)).most(1))
    # six morceaux de contour, chacun un arc : (distance et angle de son centre, son rayon, d'où, vers où). « axis + » : le bord de gauche
    q, up = math.pi / 2, half - out
    low, zero = half - into, N(net, 0.0)
    arcs = ((zero, zero, R, up, -up), (R - r, -up, r, -up, -half - q), (hole + s, -low, s, -half - q, -low - math.pi), (zero, zero, hole, -low, low), (hole + s, low, s, low + math.pi, half + q), (R - r, low * 0 + up, r, half + q, up))
    j, at, L = i % total, 0, [zero] * 4
    for n, (d, c, rad, a, z) in zip(STEPS, arcs):
        here = j.over(at - .5) * j.under(at + n - .5)
        t = (j - at) / (n - 1)
        for m, v in enumerate((d, c, rad, a + (z - a) * t)):
            L[m] = L[m] + here * v
        at += n
    d, c, rad, a = L[0], axis + L[1], L[2], axis + L[3]
    x, y = (d * c.cos() + rad * a.cos()) / R * w, (d * c.sin() + rad * a.sin()) / R * h
    ring = net("GeometryNodeCurvePrimitiveCircle", {"Resolution": total, "Radius": 1.0}, mode="RADIUS").outputs[0]
    line = net("GeometryNodePoints", {0: (many * sweep.over(1e-5)).v}).outputs[0]
    P = net("GeometryNodeRealizeInstances", {0: net("GeometryNodeInstanceOnPoints", {0: line, "Instance": ring}).outputs[0]}).outputs[0]
    P = net("GeometryNodeSetPosition", {0: P, "Position": net.vec("ADD", mid, net.xyz(x.v, y.v, 0.0))}).outputs[0]
    # le tour complet, d'un seul morceau : deux cercles, sans couture
    whole, p = many.under(1.5) * sweep.over(.99999), net("ShaderNodeSeparateXYZ", {0: position(net)}).outputs
    big = net("GeometryNodeCurvePrimitiveCircle", {"Resolution": ARC * 2, "Radius": 1.0}, mode="RADIUS").outputs[0]
    small = net("GeometryNodeCurvePrimitiveCircle", {"Resolution": ARC * 2, "Radius": (hole / R).v}, mode="RADIUS").outputs[0]
    small = net("GeometryNodeSwitch", {0: hole.over(1e-5).v, 2: small}, input_type="GEOMETRY").outputs[0]
    full = net("GeometryNodeSetPosition", {0: join(net, big, small), "Position": net.vec("ADD", mid, net.xyz((N(net, p[0]) * w).v, (N(net, p[1]) * h).v, 0.0))}).outputs[0]
    return net("GeometryNodeSwitch", {0: whole.v, 1: P, 2: full}, input_type="GEOMETRY").outputs[0]


def angles(net, geo, I, letters=False):
    """Le rayon d'un angle dépend du quart de la forme où il est"""
    def radius(curves):
        from .fx_plus import N
        b = net("GeometryNodeBoundBox", {0: curves}).outputs
        mid = net.vec("MULTIPLY", net.vec("ADD", b["Min"], b["Max"]), (.5, .5, .5))
        p, m = (net("ShaderNodeSeparateXYZ", {0: v}).outputs for v in (position(net), mid))
        right, top = (N(net, p[k]).over(N(net, m[k])) for k in (0, 1))
        a, b, c, d = (N(net, px(net, I[k], 0.0)) for k in ("Haut gauche", "Haut droite", "Bas droite", "Bas gauche"))
        return (top * ((1 - right) * a + right * b) + (1 - top) * (right * c + (1 - right) * d)).v
    return corner_by(net, geo, I, letters, radius)


BODY = {"camembert": camembert, "angles": angles}
