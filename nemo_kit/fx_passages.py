"""Ce qui fait partir, arriver ou bouger un calque, arrivé avec la 0.9 : la page qui tourne, l'encre qui s'étale, les pixels triés, la secousse de caméra"""
import math
from . import fx_plus
from .comp import PX
from .fx_bend import BODY, box, deform
from .fx_feuille import grain
from .fx_lecture import flat, range_
from .fx_papier import noise
from .fx_plus import N, dist, grey, times, turned, xy
from .fx_remue import clock, rand, tic
from .fx_studio import pave
from .fx_verre import over


# ---------------------------------------------------------------- page
def page(L):
    """La page se décolle par un coin et s'enroule sur un tube ; d : distance à la ligne où elle quitte la table"""
    net, v = L.net, L.v
    t, R = v("angle").rad(), v("rayon").least(1)
    nx, ny = t.sin(), -t.cos()
    half = (abs(nx) * L.w + abs(ny) * L.h) * .5
    d = L.x * nx + L.y * ny - (half + 1 - v("fin") * .01 * (half * 2 + R * 1.2 + 2))
    th = (d / R).least(-1).most(1).op("ARCSINE")
    flatpart, roll = d.under(0), d.under(R)
    # ce qu'on voit de dos : le haut du tube, puis la page couchée après avoir fait le demi-tour
    s = flatpart * (math.pi * R - d) + (1 - flatpart) * ((math.pi - th) * R)
    X, Y = L.x + (s - d) * nx, L.y + (s - d) * ny
    back, a = L.at(X, Y)
    k, dark = v("transparence") * .01, v("ombre") * .01
    back = net.vec("ADD", times(net, back, k), times(net, L.col("dos"), a * (1 - k)))
    q = (d / R).least(-3).most(1)                       # le papier tourne : il s'éclaire en montant, puis file dans l'ombre
    rond = (1 - (q * q)).least(0).root()
    shine = .9 - q.span(-3, -.9, True) * .13 + (1 - abs(q + .1).span(0, .85, True)) * .2 - (1 - rond) * q.over(0) * .58
    back, a = times(net, back, shine * (1 + grain(net, X, Y) * .8)), a * roll
    # ce qu'on voit de face : la page à plat, puis le pied du tube
    front, b = L.at(L.x + (th * R - d) * nx * (1 - flatpart), L.y + (th * R - d) * ny * (1 - flatpart))
    out = pave(X, Y, N(net, L.w * .5), N(net, L.h * .5), 0.0).least(0)      # à quelle distance du bord de la page retournée
    porte = 1 - (1 - (1 - out.span(0, R * .75, True)) ** 1.6 * .5) * (1 - (1 - out.span(0, 5, True)) * .28)
    front, b = times(net, front, 1 - ((porte * flatpart) + (1 - flatpart) * (.42 + q.least(0) * .4)) * dark), b * roll
    shade = ((1 - d.span(R * .4, R * 3.6, True)) ** 1.5 * .72 + (1 - d.span(R * .85, R * 1.35, True)) * .3) * (1 - flatpart) * dark * v("fin").over(.01)
    c, w = over(L, (0, 0, 0), shade * L.a, times(net, front, roll), b)
    c, w = over(L, c, w, times(net, back, roll), a)
    on = v("fin").over(.01)
    c, w = net.mix(on.v, times(net, L.src, L.a), c), L.a + (w - L.a) * on
    return flat(net, c, w), w


# ---------------------------------------------------------------- encre
def tache(net, v, x, y, diag):
    """→ distance au front de l'encre, en pixels : négative là où elle est passée"""
    s, z = v("taille").least(2), v("graine") * 4.1
    d = dist(x - v("x"), y - v("y"))
    for n in range(1, 3):                               # deux autres gouttes tombent un peu plus tard
        a, b, c = rand(net, n, v("graine"), 9.2)
        d = d.most(dist(x - v("x") - (a - .5) * v("portee") * 1.3, y - v("y") - (b - .5) * v("portee") * 1.3) + v("portee") * (.12 + c * .3))
    q = N(net, noise(net, x, y, s, z, 3.5, .55)["Fac"]) - .5             # de larges lobes, puis des fibres qui boivent plus loin que les autres
    turn = (y - v("y")).op("ARCTAN2", x - v("x"))
    fibre = N(net, noise(net, turn * 24, d / (s * .8), 1.0, z + 3.3, 3.0, .62)["Fac"]) - .47
    fine = N(net, noise(net, x, y, s * .09, z + 6.1, 4.0, .65)["Fac"]) - .5
    far = v("portee").least(1)
    rest = (dist(v("x"), v("y")) + diag - far).least(0) * v("fin").span(60, 100, True)      # quelle que soit la portée, à 100 % l'encre a tout couvert
    return d + q * s * 2.1 - fibre.least(0) ** 1.5 * s * 1.15 + fine * s * .3 - rest - (v("fin") * .01 * (far + s * 2.6) - s * 1.25)


def encre(L):
    """Devant, une eau claire à peine teintée ; puis le bord où le pigment s'est amassé ; derrière, un lavis qui s'éclaircit"""
    net, v = L.net, L.v
    d, wet = tache(net, v, L.x, L.y, 1100 if L.forme else math.hypot(L.w, L.h) / 2), v("bave").least(1)
    k, ink = v("force") * .01, L.col("couleur")
    pool = N(net, noise(net, L.x, L.y, v("taille").least(2) * .45, v("graine") + 7.7, 4.0, .6)["Fac"])
    grain = N(net, noise(net, L.x, L.y, 2.6, 3.9, 3.0, .7)["Fac"]) - .5
    inside = 1 - (d + grain * 5).span(-1.2, 1.6, True)
    show = 1 - inside if L.opt["sens"] else inside
    s = d if L.opt["sens"] else d * -1                  # à quelle distance du front, du côté qu'on voit
    bord = s.span(-1, wet * .06 + .8, True) * (1 - s.span(wet * .1, wet * .6, True)) * (.55 + pool * .7)
    lavis = (1 - s.span(0, wet * 3.4, True)) * (.24 + pool * .62)
    tint = ((bord * .85 + lavis * .8) * (1 + grain * 1.1) * k).least(0).most(1)
    dye = net.vec("POWER", net.vec("ADD", ink, (.02, .02, .02)), grey(net, tint * 1.15))       # l'encre teinte ce qui est dessous sans le cacher
    c = net.vec("MULTIPLY", L.src, dye)
    c = net.mix((bord * k * .45).most(1).v, c, ink)
    return c, show * L.a


# ---------------------------------------------------------------- pixels triés
def trie(L):
    """Le long de chaque colonne, le point le plus clair d'avant s'étire jusqu'à en rencontrer un plus clair que lui"""
    net, v, taps = L.net, L.v, 24
    t, wide = v("angle").rad(), v("epais").least(1)
    nx, ny = t.sin(), -t.cos()
    row = ((L.x * ny - L.y * nx) / wide).floor()
    a, b, _c = rand(net, row, v("graine"), 2.9)
    reach = v("longueur").least(0) * (1 + (a - .75) * v("hasard") * .013).least(.03)
    low = v("seuil") * .01
    back = (row + .5) * wide - (L.x * ny - L.y * nx)
    X, Y = L.x + ny * back, L.y - nx * back             # toute la colonne lit son milieu
    y0 = L.clarte(times(net, L.src, L.a)).most(1.2)

    def one(k, s):
        f = (k + b) / taps
        c, w = L.at(X - nx * reach * f, Y - ny * reach * f, "EXTEND")
        y = L.clarte(c)
        key = (y - f * f * .55 * (1 - low * .5)) * y.over(low)
        best = key.over(s["K"])
        return {"C": net.vec("ADD", times(net, s["C"], 1 - best), times(net, c, best)), "K": s["K"].least(key), "A": s["A"] + (w - s["A"]) * best}
    s = L.sums({"C": "VECTOR", "K": "FLOAT", "A": "FLOAT"}, one, taps)
    on = (s["K"].span(0, .04) * (s["K"] - y0 * .82).span(0, .1) * v("longueur").over(.5)).most(1)
    c = net.mix(on.v, times(net, L.src, L.a), s["C"])
    w = L.a + (s["A"] - L.a) * on
    return flat(net, c, w), w


# ---------------------------------------------------------------- secousse
def shake(net, v, t, w, h):
    """→ (décalage en largeur, en hauteur, angle) à l'instant t. depart et amorti : un choc, qui se calme"""
    rate, z = t * v("cadence"), v("graine") * 6.1
    a, b, c = fx_plus.rgb(net, noise(net, rate, z, 1.0, 3.3, 1.5, .55)["Color"])
    gone, calm = t - v("depart"), v("amorti")
    k = calm.under(.01) + calm.over(.01) * (1 - gone / calm.least(.01)).least(0).most(1) ** 2
    k = k * gone.over(-1e-4)
    return (a - .5) * v("quantite") * k * 3.4, (b - .5) * v("quantite") * k * 3.4, (c - .5) * v("rot").rad() * k * 3.4


def moved(net, v, x, y, t, w, h):
    dx, dy, turn = shake(net, v, t, w, h)
    X, Y = turned(x - dx, y - dy, -turn)
    zoom = 1 + v("cadre") * .01
    return X / zoom, Y / zoom


def secousse(L):
    net, v = L.net, L.v
    t, c, a = clock(net), None, None
    for k in range(6):                                  # le mouvement pendant que l'obturateur est ouvert
        q, w = L.at(*moved(net, v, L.x, L.y, t + (k / 6 - .42) * v("flou") * .0004, L.w, L.h))
        c, a = (q, w) if c is None else (net.vec("ADD", c, q), a + w)
    return flat(net, times(net, c, 1 / 6), a / 6), a / 6


def secousse_forme(net, geo, I, how=None):
    from .fx_table_090 import FX
    from .langue import fr
    N_ = {q[0]: fr(q[1]) for q in FX["secousse"][3]}
    v = lambda k: N(net, I[N_[k]])
    cx, cy, _a, _b = box(net, geo, how)

    def off(p):
        x, y = xy(net, p)
        dx, dy, turn = shake(net, v, clock(net), None, None)
        X, Y = turned((x - cx) * PX, (cy - y) * PX, turn)
        zoom = 1 + v("cadre") * .01
        return net.xyz(((X * zoom + dx) / PX + cx - x).v, (cy - (Y * zoom + dy) / PX - y).v)
    return (how or deform)(net, geo, I["Matière"], off)


range_("page", page, decoupe=True)
range_("trie", trie, decoupe=True)
range_("encre", encre, forme=encre, decoupe=True)
range_("secousse", secousse, image=False, decoupe=True)
BODY["secousse"] = secousse_forme
