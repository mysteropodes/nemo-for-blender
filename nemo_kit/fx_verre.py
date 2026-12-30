"""Du verre devant l'image, arrivé avec la 0.9 : une plaque de verre liquide, une loupe, une boule"""
import math
from . import fx_plus
from .fx_lecture import flat, range_
from .fx_plus import N, dist, grey, rgb, times
from .fx_remue import turning


def pave(x, y, a, b, r):
    """Distance au bord d'un rectangle arrondi : négative dedans"""
    p, q = abs(x) - (a - r), abs(y) - (b - r)
    return dist(p.least(0), q.least(0)) + p.least(q).most(0) - r


def over(L, c, a, c2, a2):
    """(c2, a2) posé sur (c, a), couleurs déjà multipliées par leur transparence"""
    return L.net.vec("ADD", c2, times(L.net, c, 1 - a2)), a2 + a * (1 - a2)


def verre(L):
    net, v = L.net, L.v
    X, Y = L.x - v("x"), L.y - v("y")
    a, b = v("largeur").least(2) * .5, v("hauteur").least(2) * .5
    r = v("rond").least(0).most(a.most(b))
    sd = lambda p, q: pave(X + p, Y + q, a, b, r)
    d = sd(0, 0)
    gx, gy = sd(1.5, 0) - sd(-1.5, 0), sd(0, 1.5) - sd(0, -1.5)
    n = dist(gx, gy).least(.01)
    nx, ny = gx / n, gy / n
    inside = 1 - d.span(-.8, .4)
    e = (1 + d / v("epais").least(1)).least(0).most(1)  # le bord bombé : 0 au plat, 1 à la tranche
    bend = (1 - (1 - e * e).root()) * v("force")
    part = v("arc") * .0025
    seen, glass = [], None
    for j, k in enumerate((1 + part, 1.0, 1 - part)):   # chaque couleur se courbe un peu plus que la suivante
        q = bend * k
        c, w = L.soft(v("flou").least(.01), None, (L.x - nx * q, L.y - ny * q))
        seen.append(rgb(net, c)[j])
        glass = glass or w
    c = net.xyz(*(q.v for q in seen))
    clear = v("clair") * .01
    c, glass = net.vec("ADD", times(net, c, 1 - clear), grey(net, clear)), glass + (1 - glass) * clear
    rim = d.span(-3.4, -1.0) * v("reflet") * .01
    t = v("lumiere").rad()
    lit = abs(nx * t.sin() - ny * t.cos()) ** 3
    shine = rim * (.12 + lit * .95) + e.span(.2, 1, True) * (-ny).least(0) * v("reflet") * .0012
    c, glass = net.vec("ADD", c, grey(net, shine)), glass.least(shine)
    shade = (1 - pave(X, Y - 9, a, b, r).span(-6, 24)) * v("ombre") * .0064
    base, w = over(L, times(net, L.src, L.a), L.a, (0, 0, 0), shade * L.a)
    out = net.mix(inside.v, base, c)
    w = w + (glass - w) * inside
    return flat(net, out, w), w


def loupe(L):
    net, v = L.net, L.v
    X, Y, R = L.x - v("x"), L.y - v("y"), v("rayon").least(2)
    r = dist(X, Y) / R
    inside = 1 - r.span(1 - 1.2 / R, 1)
    zoom = 1 / (v("zoom") * .01).least(.05) - 1 + r.span(.6, 1, True) * v("courbe") * .004
    c, w = L.at(L.x + X * zoom, L.y + Y * zoom)
    glint = (1 - (dist(X + R * .38, Y + R * .46) / (R * .44)).span(.2, 1, True)) * v("reflet") * .0035
    c, w = net.vec("ADD", c, grey(net, glint)), w.least(glint)
    shade = (1 - (dist(X - R * .06, Y - R * .12) / R).span(.92, 1.32, True)) * v("ombre") * .01 * (1 - inside)
    base = over(L, times(net, L.src, L.a), L.a, (0, 0, 0), shade)
    out, w = net.mix(inside.v, base[0], c), base[1] + (w - base[1]) * inside
    wide = v("monture").least(0) * .5
    ring = (1 - abs(dist(X, Y) - R).span(wide - .6, wide + .6)) * wide.over(.05)
    tone = .45 + ((-X - Y) / R * .7).span(-1, 1) * 1.1 + (1 - (abs(dist(X, Y) - R + wide * .3) / wide.least(.1)).most(1)) * .35
    out, w = over(L, out, w, times(net, times(net, L.col("couleur"), tone), ring), ring)
    return flat(net, out, w), w


def sphere(L):
    """L'image, enroulée sur une boule qui tourne : un tour en montre l'endroit puis le miroir, pour qu'aucune couture ne se voie"""
    net, v = L.net, L.v
    R = v("rayon").least(2)
    X, Y = (L.x - v("x")) / R, (L.y - v("y")) / R
    r2 = X * X + Y * Y
    m = 1 - r2.root().span(1 - 1.4 / R, 1)
    Z = (1 - r2).least(0).root()
    t = v("incline").rad()
    P, Q = fx_plus.turned(X, Y, -t)
    lat, lon = Q.least(-1).most(1).op("ARCSINE"), P.op("ARCTAN2", Z.least(1e-3))
    u = (lon / fx_plus.TAU + turning(net, v, .2) + .5).fract() * 2 * v("fois").round().least(1)
    u = 1 - abs(u % 2 - 1)
    c, w = L.at((u - .5) * (L.w - 4), lat / math.pi * (L.h - 4), "EXTEND")
    k = v("lumiere").rad()
    lit = (X * k.sin() * .75 - Y * k.cos() * .75 + Z * .66).least(0)
    dark = v("ombre") * .01
    c = times(net, c, 1 - dark + dark * (.12 + lit * 1.05))
    glint = lit ** 30 * v("reflet") * .01
    c, w = net.vec("ADD", c, grey(net, glint)), w.least(glint)
    return flat(net, c, w), w * m


range_("verre", verre)
range_("loupe", loupe)
range_("sphere", sphere, decoupe=True)
