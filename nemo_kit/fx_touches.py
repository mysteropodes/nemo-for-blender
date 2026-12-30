"""Peinture à l'huile, arrivée avec la 0.9 : de vraies touches posées l'une sur l'autre, des plus larges aux plus fines, chacune avec sa couleur, son sens et ses poils de pinceau"""
import math
from . import fx_plus
from .fx_lecture import flat, range_
from .fx_papier import noise
from .fx_plus import N, dist, grey, times
from .fx_remue import rand, tic

COUCHES, PASSES = 3, 5                                  # des touches larges aux touches fines ; pour chaque taille, combien de fois on passe


def pose(L, now, r, base, avant, ecart, n, rang):
    """Une famille de touches, une par grande case, jamais deux au même endroit → (couleur, ce qu'elle couvre, relief)"""
    net, two = L.net, r * 2.1
    ox, oy = n * two * .37 + rang * 31.7, n * two * .59 + rang * 17.3
    gx, gy = ((L.x + ox) / two).floor(), ((L.y + oy) / two).floor()
    a, b, c = rand(net, gx + n * 57.0, gy + rang * 91.0, now + 1.3)
    cx, cy = (gx + .4 + a * .2) * two - ox, (gy + .4 + b * .2) * two - oy
    # le sens de la touche : le long des formes de l'image, ou d'un courant lent là où elle est unie
    e, four = r * .4, []
    for p, q in ((e, 0), (-e, 0), (0, e), (0, -e)):
        four.append(L.at(cx + p, cy + q, "EXTEND"))
    y = [L.clarte(k) for k, _w in four]
    fx, fy = y[0] - y[1], y[2] - y[3]
    flow = N(net, noise(net, cx, cy, 300.0, now + 3.1, 0.0)["Fac"]) * 11 + (c - .5) * .3
    wx, wy = flow.cos() * .07 - fy, flow.sin() * .07 + fx
    m = dist(wx, wy).least(1e-4)
    ux, uy = wx / m, wy / m
    X, Y = L.x - cx, L.y - cy
    s, t = (X * ux + Y * uy) / r, (Y * ux - X * uy) / r
    t = t + s * s * (a - .5) * .45                      # la main tourne un peu
    poils = N(net, noise(net, t * r / 2.1 + a * 90, s * .7 + b * 70, 1.0, 2.2, 2.0, .6)["Fac"])
    wide = (.2 + c * .07) * (1 - s ** 4 * .55)
    seche = (poils - .5) * .22
    body = 1 - (abs(t) + seche * .5).span(wide - .05, wide + .015)
    ends = 1 - (abs(s) + seche * (1 + s.span(0, 1) * 1.8)).span(.78, .86)
    on = body * ends
    ink, whole = net.xyz(0.0, 0.0, 0.0), N(net, 0.0)
    for q, w in four:
        ink, whole = net.vec("ADD", ink, q), whole + w
    ink = times(net, ink, 1 / whole.least(.01))
    clair = L.clarte(ink)
    on = on * (1 - abs(clair - base).span(.1, .2, True))        # la touche s'arrête au bord des formes
    on = on * abs(clair - L.clarte(avant)).span(ecart * .5, ecart, True)       # les petites touches ne reviennent que là où il manque un détail
    ink = times(net, ink, .93 + (a + b) * .07)
    haut = (poils - .5) * 1.8 + (t / wide).most(1).least(-1) ** 3 * (uy * .5 + ux * .8) * -.34 + (abs(s) - .62).least(0) * .5
    return ink, on * (whole * .25).span(.3, .7), haut


def huile(L):
    net, v = L.net, L.v
    now, r = tic(net, v("cadence")) * 2.7, v("taille").least(.5)
    c, w = dessous(L, r * .8, now)
    base, fin, fond = L.clarte(c), r.span(.5, 3), c

    def passe(k, s):
        rang, n = (k / PASSES).floor(), (k % PASSES).round()
        here = net.mix(k.under(.5).v, net.vec("ADD", s["C"], (0, 0, 0)), fond)
        avant = net.mix(n.under(.5).v, net.vec("ADD", s["Avant"], (0, 0, 0)), here)
        ink, on, h = pose(L, now, r * 3.5 * (rang * math.log(.57)).op("EXPONENT"), base, avant, rang * .04 + 1e-4, n, rang)
        on = on * fin
        return {"C": net.mix(on.v, here, ink), "Avant": avant, "Haut": s["Haut"] + (h - s["Haut"]) * on}
    s = L.sums({"C": "VECTOR", "Avant": "VECTOR", "Haut": "FLOAT"}, passe, COUCHES * PASSES)
    c, haut = s["C"], s["Haut"]
    c = net.vec("MAXIMUM", c, (0, 0, 0))
    grey_ = grey(net, net.vec("DOT_PRODUCT", c, (.299, .587, .114)))
    c = net.vec("ADD", grey_, times(net, net.vec("SUBTRACT", c, grey_), 1 + v("vif") * .01))
    toile = (L.x * 1.25).sin() * (L.y * 1.25).sin() * .035
    k = (haut + toile) * v("relief") * .0085
    shine = (haut - .42).least(0) * v("relief") * .0011        # la pâte accroche la lumière sur ses crêtes
    return net.vec("ADD", times(net, net.vec("MAXIMUM", c, (0, 0, 0)), (1 + k).least(.25)), grey(net, shine)), w


def dessous(L, r, now):
    """La première couche : la couleur du côté le plus uni autour de chaque point, pour que les bords restent francs"""
    net = L.net
    a, b, _c = fx_plus.rgb(net, noise(net, L.x, L.y, r * 2.6, now, 1.0)["Color"])
    X, Y = L.x + (a - .5) * r * 1.1, L.y + (b - .5) * r * 1.1
    if not L.compo:
        return secteurs(L, X, Y, r)
    q = net("CompositorNodeKuwahara", {"Image": L.read(X, Y, L.img, "EXTEND")[0], "Size": L.size(r.v), "Uniformity": 4, "Sharpness": .9, "Eccentricity": 1.6})
    q.inputs["Type"].default_value = "Anisotropic"
    c, w = L.alpha(q.outputs[0])
    return flat(net, c, w), w


def secteurs(L, X, Y, r):
    """Quatre quartiers autour du point : chacun sa moyenne et son désordre"""
    net, (a, b), taps = L.net, L.xi(91), 32
    names = {**{f"C{n}": "VECTOR" for n in range(4)}, **{f"{q}{n}": "FLOAT" for q in "QY" for n in range(4)}, "A": "FLOAT"}

    def one(k, s):
        n = (k % 4).round()
        t, d = (n + ((k * .618034 + b).fract())) * math.pi / 2, ((((k / 4).floor() + a) / (taps / 4)).root()) * r
        c, w = L.at(X + d * t.cos(), Y + d * t.sin(), "EXTEND")
        y = L.lum(c) ** (1 / 2.2)
        out = {"A": s["A"] + w}
        for j in range(4):
            on = 1 - (abs(n - j)).over(.5)
            out[f"C{j}"] = net.vec("ADD", s[f"C{j}"], times(net, c, on))
            out[f"Q{j}"], out[f"Y{j}"] = s[f"Q{j}"] + y * y * on, s[f"Y{j}"] + y * on
        return out
    s = L.sums(names, one, taps)
    out, whole = None, N(net, 0.0)
    for j in range(4):
        c = times(net, s[f"C{j}"], 4 / taps)
        y = s[f"Y{j}"] * (4 / taps)
        mess = (s[f"Q{j}"] * (4 / taps) - y * y).least(0)
        k = 1 / (1e-4 + mess) ** 2
        c = times(net, c, k)
        out, whole = c if out is None else net.vec("ADD", out, c), whole + k
    w = s["A"] / taps
    return times(net, out, 1 / (whole * w.least(.01))), L.a


range_("huile", huile)
