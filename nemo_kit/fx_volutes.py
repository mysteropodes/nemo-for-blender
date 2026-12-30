"""Dessins et couleurs arrivés avec la 0.9 : volutes d'encre, courbes de niveau, hologramme, garder une couleur"""
from . import fx_plus
from .fx_lecture import range_, silhouette
from .fx_papier import noise
from .fx_plus import N, dist, grey, lum, seen, times
from .fx_remue import rand, tic, turning


def remue(net, x, y, s, z, much, turns=2):
    """Pousse un point le long des lignes d'un bruit : l'encre tourne sans jamais s'amasser"""
    for k in (1.0, .5)[:turns]:
        for _n in range(2):
            size, e = s * k, 2.0
            f = lambda p, q: N(net, noise(net, p, q, size, z + k * 7, 1.0, .4)["Fac"])
            dx, dy = (f(x, y + e) - f(x, y - e)) * size / (2 * e), (f(x + e, y) - f(x - e, y)) * size / (2 * e)
            x, y = x + dx * much * k, y - dy * much * k
    return x, y


def volutes(net, src, v, col, x, y, _opt):
    s, t = v("taille").least(2), turning(net, v, .12)
    X, Y = remue(net, x, y, s, t + v("graine") * 3.3, v("remous") * .0022 * s)
    a = N(net, noise(net, X, Y, s * .42, 3 + t * .4, 5.0, .6)["Fac"])
    b = N(net, noise(net, X + 300, Y, s * .62, 8.0 + t * .3, 3.0, .55)["Fac"])
    much = v("quantite") * .01
    low = .72 - much * .3
    deep = a.span(low - .1, low + .1, True)
    c = net.mix(b.span(.36, .62, True).v, col("a"), col("b"))
    c = net.mix(b.span(.55, .72, True).v, c, col("c"))
    c = times(net, c, .55 + a.span(.45, .75, True) * .9)
    back = net.mix((v("fond") * .01).v, src, col("papier"))
    return net.mix((v("opacite") * .01).v, src, net.mix((deep * (.75 + .25 * a.span(.5, .7, True))).v, back, c))


# ---------------------------------------------------------------- courbes de niveau
def niveaux(L):
    net, v = L.net, L.v
    s, z = v("taille").least(2), turning(net, v, .1) + v("graine") * 2.3
    if L.opt["source"] and not L.forme:                 # d'après la clarté de l'image, adoucie
        gx, gy, h = L.pente(v("lisse").least(1), lambda L, c, a: L.clarte(c))
        slope = dist(gx, gy)
    else:
        f = lambda dx, dy: N(net, noise(net, L.x + dx, L.y + dy, s, z, 3.0, .45)["Fac"])
        h, slope = f(0, 0), dist(f(1, 0) - f(-1, 0), f(0, 1) - f(0, -1)) * .5
    n = v("niveaux").least(1)
    q = h * n
    off = abs((q + .5).fract() - .5) / (slope * n).least(1e-4)       # distance à la ligne la plus proche, en pixels
    main = abs(((q + .5).floor() / 5).fract() - .5).over(.45) * v("fortes").over(.5)
    wide = v("epais") * .5 * (1 + main)
    line = (1 - off.span(wide - .5, wide + .6)) * wide.over(.02) * (.62 + .38 * main.least(v("fortes").under(.5)))
    ground = net.mix(h.span(.28, .72, True).v, L.col("bas"), L.col("haut"))
    c = net.mix((v("fond") * .01).v, L.src, ground)
    return net.mix((line * v("opacite") * .01).v, c, L.col("couleur")), L.a


# ---------------------------------------------------------------- hologramme
def lignes(net, v, x, y):
    """→ (force des lignes, balayage clair, scintillement)"""
    gap, t = v("ecart").least(1), turning(net, v, 1.0)
    line = 1 - ((y / gap - t * 2.2) * fx_plus.TAU).sin().span(-.7, .7) * v("lignes") * .01
    sweep = 1 - abs((y / 420 - t * .32).fract() - .5).span(0, .11, True)
    a, b, _c = rand(net, tic(net, 24), 8.8)
    return line, sweep, 1 - v("scintille") * .01 * (a * .3 + b.under(.05) * .5)


def holo(L):
    """Fait de lumière : les ombres laissent voir derrière, les clairs brûlent, le contour brille et déborde un peu"""
    net, v = L.net, L.v
    line, sweep, blink = lignes(net, v, L.x, L.y)
    now, k = tic(net, 12), v("brouille")
    a, b, _c = rand(net, (L.y / 9).floor(), now, 4.4)
    slip = (b - .5) * k * a.over(.82) * rand(net, now, 6.6)[0].over(.45)
    X = L.x + slip
    parts = []
    for d in (v("decal"), 0, -v("decal")):
        c, w = L.at(X + d, L.y)
        parts.append((L.clarte(c), w))
    a = parts[1][1]
    edge, glow = N(net, 0.0), N(net, 0.0)
    if not L.forme:
        s = L.soft(7.0, silhouette, (X, L.y))[1]
        edge = (s * (1 - s) * 4).least(0) ** 1.4
        glow = L.soft(38.0, silhouette, (X, L.y))[1] * (1 - a) * .42
    neige = 1 + (rand(net, (L.x / 2).floor(), (L.y / 2).floor(), tic(net, 24))[0] - .5) * v("scintille") * .0055
    r, g, b = ((p[0] ** 1.5) * 1.25 + .07 for p in parts)
    tone = net.xyz((r * .8).v, g.v, (b * 1.1).v)
    tint = L.col("couleur")
    c = net.vec("MULTIPLY", tone, net.vec("ADD", times(net, tint, 1.35), (.05, .05, .05)))
    c = net.vec("ADD", c, times(net, net.vec("ADD", times(net, tint, .8), (.12, .12, .12)), edge * .75 + glow * 1.5))
    c = net.vec("ADD", c, grey(net, (g ** 3) * .28))        # les plus clairs tirent vers le blanc
    c = times(net, c, line * blink * neige * (1 + sweep * .9) * v("force") * .01)
    clear = (.16 + g * .8 + edge * .6).most(1) * (.5 + line * .5)
    keep = 1 - v("transparence") * .01 * (1 - clear)
    whole = a.least(parts[0][1]).least(parts[2][1])
    k = v("melange") * .01
    return net.mix(k.v, c, L.src), (whole * keep).least(glow * v("force").most(100) * .01) * (1 - k) + L.a * k


# ---------------------------------------------------------------- garder une couleur
def garde(net, src, v, col):
    """On compare les teintes, pas la lumière : l'ombre d'un objet rouge reste rouge"""
    def hue(c):
        r, g, b = fx_plus.rgb(net, net.vec("MAXIMUM", c, (0, 0, 0)))
        return times(net, c, 1 / (r + g + b + .01))
    d = N(net, net.vec("DISTANCE", hue(src), hue(col("couleur"))))
    low = v("tol") * .008
    far = d.span(low, low + (v("doux") * .008).least(.002), True)
    y = lum(net, src)
    dull = seen(net, net.xyz(y.v, y.v, y.v), True)
    dull = net.vec("MULTIPLY", dull, net.mix((v("teinter") * .01).v, (1, 1, 1, 1), col("teinte_nb")))
    return net.mix((far * v("total") * .01).v, src, times(net, dull, 1 + v("lum") * .01))


fx_plus.LIGHTS["volutes"] = volutes
fx_plus.TONES["garde"] = garde
range_("niveaux", niveaux, forme=niveaux)
range_("holo", holo, forme=holo, decoupe=True)
