"""Papier froissé, arrivé avec la 0.9 : la feuille est faite de petites pyramides plates, grandes puis fines. Chaque arête est droite et nette, et ses deux côtés prennent la lumière autrement."""
from . import fx_plus
from .fx_lecture import flat, range_
from .fx_papier import noise
from .fx_plus import N, dist, times

TAILLES = ((1.0, 1.0, .5), (.47, .62, 1.9), (.21, .36, 3.7))     # taille des facettes, combien elles penchent, de combien on tourne


def plis(L):
    """→ (pente en largeur, en hauteur, usure des arêtes, creux des vallées)"""
    net, v = L.net, L.v
    s, seed, t = v("taille").least(4), v("graine") * 5.3, v("evolution") / 180
    a, b, soft = fx_plus.rgb(net, noise(net, L.x, L.y, s * .9, seed + t, 1.5)["Color"])
    X, Y = L.x + (a - .5) * s * .4, L.y + (b - .5) * s * .4
    dx = dy = usure = creux = N(net, 0.0)
    for k, much, turn in TAILLES:
        size, e = s * k * .8, 1.1
        turn = seed + turn
        c, d = turn.cos(), turn.sin()

        def bord(p, q, feature="DISTANCE_TO_EDGE"):
            x, y = ((X + p) * c - (Y + q) * d) / size, ((X + p) * d + (Y + q) * c) / size
            return net("ShaderNodeTexVoronoi", {"Vector": net.xyz((x + k * 31).v, (y * .8 + seed).v), "Scale": 1.0, "Randomness": 1.0}, voronoi_dimensions="2D", feature=feature).outputs
        f = lambda p, q: N(net, bord(p, q)["Distance"]) * size
        h = f(0, 0)
        gx, gy = (f(e, 0) - f(-e, 0)) / (2 * e), (f(0, e) - f(0, -e)) / (2 * e)
        up, plat, _r = fx_plus.rgb(net, bord(0, 0, "F1")["Color"])
        up = (up.over(.5) * 2 - 1) * (.35 + plat * .65) * much      # une facette monte, sa voisine descend
        dx, dy = dx + gx * up, dy + gy * up
        fold = (1 - dist(gx, gy)).least(0).most(1)      # la pente change d'un coup : on est sur une arête
        usure = usure + fold * much ** 2 * (.4 + soft)
        creux = creux + (1 - h.span(0, size * .16, True)) * much
    return dx, dy, usure, creux


def froisse(L):
    net, v = L.net, L.v
    dx, dy, usure, creux = plis(L)
    k = v("quantite") * .01
    c, a = L.at(L.x + dx * k * v("decal") * .8, L.y + dy * k * v("decal") * .8)
    f = lambda d: N(net, noise(net, L.x + d, L.y - d, 5.0, 3.3, 4.0, .7)["Fac"])
    fibres = (f(0) - f(1.3)) * .7                       # le grain de la feuille, éclairé du même côté
    t = v("lumiere").rad()
    lx, ly = t.sin(), t.cos() * -1
    nx, ny = dx * k * -.54, dy * k * -.54
    z = 1 / (nx * nx + ny * ny + 1).root()
    lit = (nx * lx + ny * ly) * z                       # à plat, vaut 0
    shine = (lit - .24).least(0) ** 2 * k.most(1) * .9
    shade = (1 + lit * 1.35 - (1 - z)) * (1 - (creux * k * .1).most(.4)) + fibres * k.most(1)
    c = times(net, flat(net, c, a), shade.least(.06))
    c = net.mix((usure * k * .16).most(.5).v, c, net.vec("ADD", times(net, c, .8), (.3, .295, .28)))
    return net.vec("ADD", c, net.xyz(shine.v, shine.v, shine.v)), a


range_("froisse", froisse, forme=froisse, decoupe=True)
