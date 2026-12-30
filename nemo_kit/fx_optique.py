"""Ce que fait un objectif ou une pellicule, arrivé avec la 0.9 : le flou d'objectif, le flou progressif, le grain et les halos d'un vieux film"""
from . import fx_plus
from .fx_lecture import add, flat, range_
from .fx_papier import noise
from .fx_plus import N, grey, times, turned
from .fx_remue import rand, tic


def objectif(L):
    """Les points très clairs deviennent des disques : leur lumière compte plus que celle du reste"""
    v = L.v
    much, low = v("lumiere") * .04 * (v("rayon") / 3).least(0).most(1), v("seuil") * .01

    def f(L, c, a):
        return times(L.net, c, 1 + L.clarte(c).span(low, (low + .3).least(.01), True) * much), a
    L.bord, L.calme = "EXTEND", True
    c, a = L.disque(v("rayon").least(0), v("lames"), v("angle"), f)
    return flat(L.net, c, a), a


def nettete(L):
    """→ 0 où l'image reste nette, 1 où elle est la plus floue"""
    v = L.v
    X, Y = turned(L.x - v("x"), L.y - v("y"), -v("angle").rad())
    d = {0: lambda: abs(Y), 1: lambda: fx_plus.dist(X, Y), 2: lambda: -Y}[L.opt["forme"]]()
    k = (d - v("largeur") * .5).span(0, v("fondu").least(.5), True)
    return 1 - k if L.opt["sens"] else k


def progressif(L):
    L.bord = "EXTEND"
    c, a = L.varie(L.v("rayon").least(0), nettete(L))
    return flat(L.net, c, a), a


def salete(L, now, k):
    """Des poussières, et un poil ou une rayure, retirés au sort à chaque image du film → blancheur"""
    net, x, y = L.net, L.x, L.y
    gx, gy = (x / 190).floor(), (y / 190).floor()
    a, b, c = rand(net, gx, gy, now + .3)
    r = 1 + c * 3.2
    d = fx_plus.dist(x / 190 - gx - .15 - a * .7, y / 190 - gy - .15 - b * .7) * 190
    d = d + (N(net, noise(net, x, y, 3.5, now)["Fac"]) - .5) * r * 1.8
    dust = (1 - d.span(r * .6, r + .7, True)) * rand(net, gx, gy, now + 7.7)[0].under(k * .5)
    p, q, s = rand(net, now, 5.1)
    where = (p - .5) * (1600 if L.forme else L.w)
    bend = (N(net, noise(net, y, now, 90.0, 2.2)["Fac"]) - .5) * 14
    line = (1 - abs(x - where - bend).span(.3, 1.3)) * q.under(k * .55) * (.25 + s * .4)
    return dust.least(line)


def grains(L, now, y):
    """L'image est faite de grains : gros et serrés dans les ombres et les gris, presque absents des blancs. Les trois couches de couleur ne tombent pas pareil"""
    net, v = L.net, L.v
    size, much = v("taille").least(.3), v("grain") * .01 * (.1 + (1 - y) ** 1.3 * y.span(0, .16) * 1.15)
    amas = N(net, noise(net, L.x, L.y, size * 2.3, now * 5.13 + 1.9, 1.0)["Fac"]) - .5
    one = N(net, noise(net, L.x, L.y, size, now * 7.31, 1.0)["Fac"]) - .5
    hue = net.vec("SUBTRACT", noise(net, L.x, L.y, size * 1.25, now * 7.31 + 3.3, 0.0)["Color"], (.5, .5, .5))
    k = (one * 1.25 + amas * .7) * (1 + abs(one) * 1.6)
    return net.vec("ADD", grey(net, 1 + k * much * 1.55), times(net, hue, much * .75))


def pellicule(L):
    net, v = L.net, L.v
    now = tic(net, v("cadence"))
    a, b, _c = rand(net, now, 1.7)
    k = v("tremble") * .06
    X, Y = L.x + (a - .5) * k, L.y + (b - .5) * k
    c, alpha = L.at(X, Y, "EXTEND")
    if not L.forme:                                     # la lumière traverse la pellicule et revient : orange contre les clairs, puis rouge, visible seulement du côté sombre
        teinte = lambda t: net.xyz(1.0, ((1 - t) ** 2 * .5 + .035).v, ((1 - t) ** 4 * .16 + .006).v)
        halo, _a = L.halo(58.0, lambda L, c, a: (times(net, c, L.clarte(c).span(.62, .97, True)), a), teinte)
        c = add(net, c, halo, v("halo") * .034 * alpha * (1 - L.clarte(c).most(1) * .8))
        c = flat(net, c, alpha)
    old = v("teinte") * .01
    warm = net.vec("ADD", net.vec("MULTIPLY", c, (1.09, .97, .78)), (.010, .015, .022))
    c = net.mix(old.v, c, warm)
    c = net.vec("MAXIMUM", net.vec("MULTIPLY", c, grains(L, now, L.clarte(c).most(1))), (0, 0, 0))
    if not L.forme:
        d = fx_plus.dist(L.x / L.w, L.y / L.h)
        c = times(net, c, 1 - d.span(.36, .8, True) * v("vignette") * .01)
    dirt = salete(L, now, v("poussiere") * .01)
    return net.mix((dirt * .85).v, c, (.86, .84, .76, 1)), alpha


range_("objectif", objectif)
range_("progressif", progressif)
range_("pellicule", pellicule, forme=pellicule)
