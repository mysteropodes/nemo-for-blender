"""Courbure d'objectif et brume de chaleur : où chaque pixel d'une image va lire, et où va chaque point d'une forme."""
from . import fx_plus
from .comp import PX
from .fx_bend import BODY, box, deform
from .fx_plus import N, u, xy
from .fx_tons import turns


def bulge(k, r2):
    """Grossissement à cette distance du centre : 1 au centre. Reste dans l'ordre même au plus fort"""
    out = k.over(0)
    return (1 + k * r2) * out + (1 - out) / (1 - k * r2 * .85)


def lens(net, v, x, y, w, h):
    """(x, y) d'arrivée → d'où lire. Remplir le cadre : le coin reste au coin, l'image grandit au centre"""
    k = v("force") * .01
    X, Y = x - v("x"), y - v("y")
    r2 = (X * X + Y * Y) * (4 / (w * w + h * h))
    whole = 1 + (1 / (1 + k.least(0)) - 1) * v("cadre") * .01
    s = bulge(k, r2) * whole
    return X * s + v("x"), Y * s + v("y"), None


def shimmer(net, v, x, y, h):
    """L'air chaud monte : un bruit qui défile vers le haut et se déforme en route → décalage en pixels"""
    s, t = v("taille").least(1), turns(net, v)

    def noise(k, seed, rise):
        p = net.xyz((x / s * k).v, (y / s * k * .55 + t * rise).v, (t * .45 * k + seed).v)
        c = net("ShaderNodeTexNoise", {"Vector": p, "Scale": 1.0, "Detail": 1.0, "Roughness": .5}, noise_dimensions="3D").outputs["Color"]
        a, b, _c = fx_plus.rgb(net, c)
        return a - .5, b - .5
    (ax, ay), (bx, by) = noise(1.0, 0.0, 1.1), noise(2.3, 9.1, 2.2)
    low = 1 + ((y / h + .5).least(0).most(1) ** 1.5 * 1.6 - 1) * v("bas") * .01      # y vers le bas : 1 en bas
    k = v("quantite") * low * 3
    return (ax + bx * .45) * k, (ay + by * .45) * k * .45


def haze(net, v, x, y, w, h):
    dx, dy = shimmer(net, v, x, y, h)
    return x + dx, y + dy, None


# ---------------------------------------------------------------- formes et textes
def lens_shape(net, geo, I, how=None):
    cx, cy, a, b = box(net, geo, how)

    def off(p):
        x, y = xy(net, p)
        X, Y = x - u(net, I, "Centre X"), y + u(net, I, "Centre Y")
        k = N(net, I["Courbure"]) * .01
        s = 1 / bulge(k, (X * X + Y * Y) / (a * a + b * b)) * (1 + k.least(0) * N(net, I["Remplir le cadre"]) * .01)
        return net.xyz((X * (s - 1)).v, (Y * (s - 1)).v)
    return (how or deform)(net, geo, I["Matière"], off)


NAMES = {"quantite": "Quantité", "taille": "Taille", "bas": "Plus fort en bas", "vitesse": "Vitesse", "evolution": "Évolution"}


def haze_shape(net, geo, I, how=None):
    _cx, cy, _a, b = box(net, geo, how)

    def off(p):
        x, y = xy(net, p)
        dx, dy = shimmer(net, lambda k: N(net, I[NAMES[k]]), x * PX, (cy - y) * PX, b * 2 * PX)
        return net.xyz((dx / PX * -1).v, (dy / PX).v)
    return (how or deform)(net, geo, I["Matière"], off)


fx_plus.SOURCES.update(lens=lens, haze=haze)
BODY.update(lens=lens_shape, haze=haze_shape)
