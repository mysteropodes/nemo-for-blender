"""Un calque pris dans une autre matière, arrivé avec la 0.9 : gouttes qui fusionnent, papier découpé, métal liquide"""
from . import fx_plus
from .fx_feuille import dechirure, grain
from .fx_lecture import FIN, flat, range_, silhouette
from .fx_papier import noise
from .fx_plus import N, grey, times
from .fx_remue import tic, turning
from .fx_studio import rasant, renvoi, studio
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
    """→ (relief du papier autour de 1, de combien la main s'écarte du bord, duvet, numéro du dessin)"""
    now = tic(net, v("cadence")) * 3.1 + v("graine") * 1.7
    hand, duvet = dechirure(net, x, y, now)
    return 1 + grain(net, x, y, now) * v("grain") * .0167, hand * v("dechire") * .01, duvet, now


def net_grain(L):
    """Une forme ou un texte découpé dans le même papier"""
    return times(L.net, L.src, feuille(L.net, L.v, L.x, L.y)[0])


def tranche(net, v, d, wide, duvet):
    """Le bord déchiré montre l'intérieur de la feuille, plus blanc et pelucheux, et une petite marche d'ombre là où la surface s'arrête. d : pixels depuis le bord"""
    k = v("dechire") * .01
    coeur = (wide * .3).most(9) * k
    dedans = d.span(coeur * .75 + duvet * 5 - .6, coeur * .75 + duvet * 5 + .8)
    marche = dedans * (1 - d.span(coeur + 1, coeur + 3.2)) * k.span(0, .15)
    return 1 + (1 - dedans) * (.13 + duvet * .5) * k.span(0, .15) - marche * .1


def papier(L):
    net, v, L.calme = L.net, L.v, True
    rel, hand, duvet, _now = feuille(net, v, L.x, L.y)
    wide = v("marge").least(0)
    r = (wide * 1.9).least(1)                           # à la moitié de ce flou, la silhouette a grandi de la marge
    s = L.soft(r, silhouette, taps=FIN)[1]
    edge = .16 + hand * .12
    sheet = s.span(edge - .02, edge + .02, True).least(L.a) * wide.over(.1) + L.a * wide.under(.1)
    t, far = v("direction").rad(), v("distance")
    low = L.soft(r + v("lissage"), silhouette, (L.x - t.sin() * far, L.y + t.cos() * far))[1]
    near = s.span(edge * .15, edge, True) * .55         # l'ombre serrée, là où la feuille touche
    shade = 1 - (1 - low.span(.02, .6, True) * v("ombre") * .01) * (1 - near * v("ombre") * .01)
    ink = net.vec("MULTIPLY", L.src, grey(net, rel))
    white = net.vec("MULTIPLY", L.col("couleur"), grey(net, rel * tranche(net, v, (s - edge) * wide * 2.1, wide, duvet)))
    c, a = over(L, (0, 0, 0), shade, times(net, white, sheet), sheet)
    c, a = over(L, c, a, times(net, ink, L.a), L.a)
    return flat(net, c, a), a


# ---------------------------------------------------------------- métal liquide
def chrome(net, v, col, x, y, gx, gy):
    """gx, gy : de combien la surface penche. Des vagues lentes la font onduler ; elle renvoie le studio, un peu décalé d'une couleur à l'autre"""
    s = v("taille").least(1)
    t = turning(net, v, .16) + v("graine") * 2.7
    p, q, _r = fx_plus.rgb(net, noise(net, x, y * 1.25, s * 1.5, t, 0.0)["Color"])
    one = lambda a, b: N(net, noise(net, x + (p - .5) * s * 1.6 + a, y + (q - .5) * s * 1.6 + b, s, t + 4.4, 0.0)["Fac"])
    e = 2.0
    wx, wy = (one(e, 0) - one(-e, 0)) * s * .42, (one(0, e) - one(0, -e)) * s * .42
    X, Y, z = renvoi(gx + wx + x * .00022, gy + wy + y * .00035)
    part, doux = v("irise") * .0011, v("doux") * .01
    c = net.xyz(*((studio(X * k, Y * k, doux) * .96).v for k in (1 + part, 1.0, 1 - part)))
    return net.vec("MULTIPLY", c, net.mix(rasant(z, 0).v, col("couleur"), (1, 1, 1, 1)))


def metal(L):
    net, v, L.calme = L.net, L.v, True
    part = v("dessin") * .01
    r = v("relief").least(.5)
    gx, gy, _h = L.pente(r, lambda L, c, a: a * (1 - part) + L.clarte(c) * a * part)
    k = r * -1.5
    c = chrome(net, v, L.col, L.x, L.y, gx * k, gy * k)
    return net.mix((v("melange") * .01).v, c, L.src), L.a


range_("liquide", liquide, decoupe=True)
range_("papier", papier, forme=lambda L: (net_grain(L), L.a), decoupe=True)
range_("metal", metal, decoupe=True)
