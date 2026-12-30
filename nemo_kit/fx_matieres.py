"""Un calque pris dans une autre matière, arrivé avec la 0.9 : gouttes qui fusionnent, papier découpé, papier froissé, métal liquide, peinture à l'huile"""
import math
from . import fx_plus
from .fx_lecture import FIN, flat, range_, silhouette
from .fx_papier import noise
from .fx_plus import N, grey, times
from .fx_remue import tic, turning
from .fx_verre import over


def liquide(L):
    """Flouter, puis ne garder que ce qui reste assez plein : deux formes voisines se tendent la main"""
    net, v, L.calme = L.net, L.v, True
    c, a = L.soft(v("rayon").least(.1), taps=FIN + 32)
    low, soft = v("seuil") * .01, (v("doux") * .0045).least(.004 if L.compo else .025)
    k = a.span(low - soft, low + soft, True)
    return flat(net, c, a), k


# ---------------------------------------------------------------- papier découpé
def feuille(net, v, x, y):
    """→ (relief du papier autour de 1, de combien la main s'écarte du bord, de -1 à 1, numéro du dessin)"""
    now = tic(net, v("cadence")) * 3.1 + v("graine") * 1.7
    one = lambda d: N(net, noise(net, x + d, y - d, 4.4, now, 3.0, .7)["Fac"])
    rel = 1 + (one(0) - one(1.2)) * v("grain") * .024
    a, b = (N(net, noise(net, x, y, s, now + z, 2.0)["Fac"]) - .5 for s, z in ((34.0, 5.1), (9.0, 8.3)))
    return rel, (a * 2.2 + b * .9) * v("dechire") * .01, now


def net_grain(L):
    """Une forme ou un texte découpé dans le même papier"""
    return times(L.net, L.src, feuille(L.net, L.v, L.x, L.y)[0])


def papier(L):
    net, v, L.calme = L.net, L.v, True
    rel, hand, _now = feuille(net, v, L.x, L.y)
    wide = v("marge").least(0)
    r = (wide * 1.9).least(1)                           # à la moitié de ce flou, la silhouette a grandi de la marge
    s = L.soft(r, silhouette, taps=FIN)[1]
    edge = .16 + hand * .13
    sheet = s.span(edge - .035, edge + .035, True).least(L.a) * wide.over(.1) + L.a * wide.under(.1)
    t, far = v("direction").rad(), v("distance")
    low = L.soft(r + v("lissage"), silhouette, (L.x - t.sin() * far, L.y + t.cos() * far))[1]
    shade = low.span(.02, .6, True) * v("ombre") * .01
    ink = net.vec("MULTIPLY", L.src, grey(net, rel))
    white = net.vec("MULTIPLY", L.col("couleur"), grey(net, rel))
    c, a = over(L, (0, 0, 0), shade, times(net, white, sheet), sheet)
    c, a = over(L, c, a, times(net, ink, L.a), L.a)
    return flat(net, c, a), a


# ---------------------------------------------------------------- papier froissé
def plis(L):
    """Trois tailles de facettes, chacune plate et tournée au hasard → (pente en largeur, en hauteur, arêtes)"""
    net, v = L.net, L.v
    s, z = v("taille").least(4), v("graine") * 5.3 + v("evolution") / 90
    w = net.vec("SUBTRACT", noise(net, L.x, L.y, s * .8, z, 3.0)["Color"], (.5, .5, .5))
    a, b, _c = fx_plus.rgb(net, w)
    X, Y = L.x + a * s * .55, L.y + b * s * .55
    dx = dy = line = N(net, 0.0)
    for k, much, seed in ((1.0, 1.0, 1.0), (.5, .7, 4.0), (.22, .34, 7.0)):
        at = {"Vector": net.xyz((X / (s * k)).v, (Y / (s * k)).v), "W": (z + seed).v, "Scale": 1.0}
        c = net("ShaderNodeTexVoronoi", at, voronoi_dimensions="4D", feature="SMOOTH_F1")
        c.inputs["Smoothness"].default_value = .12
        p, q, _r = fx_plus.rgb(net, c.outputs["Color"])
        dx, dy = dx + (p - .5) * much, dy + (q - .5) * much
        e = net("ShaderNodeTexVoronoi", at, voronoi_dimensions="4D", feature="DISTANCE_TO_EDGE").outputs["Distance"]
        line = line + (1 - N(net, e).span(0, .05, True)) * much * .5
    return dx, dy, line


def froisse(L):
    net, v = L.net, L.v
    dx, dy, line = plis(L)
    k = v("quantite") * .01
    c, a = L.at(L.x + dx * k * v("decal"), L.y + dy * k * v("decal"))
    t = v("lumiere").rad()
    lit = dx * t.sin() - dy * t.cos()
    grain = N(net, noise(net, L.x, L.y, 2.4, 3.3, 3.0)["Fac"]) - .5
    shade = 1 + k * (lit * .62 - line * .2 + grain * .1)
    return times(net, flat(net, c, a), shade.least(.05).most(1.5)), a


# ---------------------------------------------------------------- métal liquide
def chrome(net, v, col, x, y, gx, gy, h):
    """Des bandes de ciel et de sol, courbées par la pente ; le rouge et le bleu se décalent sur les arêtes"""
    s = v("taille").least(1)
    n = N(net, noise(net, x, y, s, turning(net, v, .16) + v("graine") * 2.7, 1.0)["Fac"])
    at = n * 1.9 + y / (s * 3.4) + x / (s * 9) + gx * .8 + gy * 1.1 + h * .9 + turning(net, v, .1)
    part, hard = v("irise") * .0006, 1 - v("doux") * .008

    def band(o):
        u = (at + o).fract()
        wide = 1 - hard
        k = u.span(0, wide * .35 + .05, True) * (1 - u.span(.3 - wide * .2, .52, True))
        return k * .95 + .75 * u.span(.6 - wide * .1, .66, True) * (1 - u.span(.68, .86, True)) + .055
    c = net.xyz(band(0.0).v, band(part).v, band(part * 2.3).v)
    return net.vec("MULTIPLY", c, col("couleur"))


def metal(L):
    net, v, L.calme = L.net, L.v, True
    part = v("dessin") * .01
    r = v("relief").least(.5)
    gx, gy, h = L.pente(r, lambda L, c, a: a * (1 - part) + L.clarte(c) * a * part)
    c = chrome(net, v, L.col, L.x, L.y, gx * r, gy * r, h)
    return net.mix((v("melange") * .01).v, c, L.src), L.a


# ---------------------------------------------------------------- peinture à l'huile
def huile(L):
    """La couleur du côté le plus uni autour de chaque point : les détails se rangent en touches, les bords restent francs"""
    net, v = L.net, L.v
    now, r = tic(net, v("cadence")) * 2.7, v("taille").least(.5)
    a, b, _c = fx_plus.rgb(net, noise(net, L.x, L.y, r * 2.6, now, 1.0)["Color"])
    X, Y = L.x + (a - .5) * r * 1.1, L.y + (b - .5) * r * 1.1      # la touche n'est pas droite
    if L.compo:
        c = L.read(X, Y, L.img, "EXTEND")[0]
        for k in (1.0, .45):
            q = net("CompositorNodeKuwahara", {"Image": c, "Size": L.size((r * k).v), "Uniformity": 4, "Sharpness": .9, "Eccentricity": 1.6})
            q.inputs["Type"].default_value = "Anisotropic"
            c = q.outputs[0]
        c, w = L.alpha(c)
        c = flat(net, c, w)
    else:
        c, w = secteurs(L, X, Y, r)
    c = net.vec("MAXIMUM", c, (0, 0, 0))
    y = L.clarte(c)
    p, q = X / r * 1.4, Y / r * 1.4                     # les poils du pinceau suivent les tons
    bend = y * 5
    hair = N(net, noise(net, p * bend.cos() + q * bend.sin(), (q * bend.cos() - p * bend.sin()) * .16, 1.0, now + 4.4, 2.0)["Fac"]) - .5
    grey_ = grey(net, net.vec("DOT_PRODUCT", c, (.299, .587, .114)))
    c = net.vec("ADD", grey_, times(net, net.vec("SUBTRACT", c, grey_), 1 + v("vif") * .01))
    return times(net, net.vec("MAXIMUM", c, (0, 0, 0)), (1 + hair * v("relief") * .013).least(.2)), w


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


range_("liquide", liquide, decoupe=True)
range_("papier", papier, forme=lambda L: (net_grain(L), L.a), decoupe=True)
range_("froisse", froisse, forme=froisse, decoupe=True)
range_("metal", metal, decoupe=True)
range_("huile", huile)
