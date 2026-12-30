"""Du verre devant l'image, arrivé avec la 0.9 : une plaque de verre liquide, une loupe, une boule"""
import math
from . import fx_plus
from .fx_lecture import flat, range_
from .fx_plus import N, dist, grey, rgb, times, turned
from .fx_remue import turning
from .fx_studio import boites, fenetre, pave, rasant, renvoi, studio


def over(L, c, a, c2, a2):
    """(c2, a2) posé sur (c, a), couleurs déjà multipliées par leur transparence"""
    return L.net.vec("ADD", c2, times(L.net, c, 1 - a2)), a2 + a * (1 - a2)


def bombe(e):
    """Le profil du bord : un carré très arrondi, à plat au milieu, à pic au bord. e : 0 au plat, 1 à la tranche → (hauteur, pente)"""
    q = (1 - e ** 4).least(.004)
    return q ** .25, e ** 3 / q ** .75


def plie(pente):
    """De combien un rayon est dévié en entrant dans du verre (indice 1,5), selon la pente"""
    s = pente / (pente * pente + 1).root() / 1.5
    dedans = s / (1 - s * s).root()
    return (pente - dedans) / (1 + pente * dedans)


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
    e = (1 + d / v("epais").least(1)).least(0).most(1)
    haut, pente = bombe(e)
    bend = plie(pente) * (haut * .65 + .35) * v("force")
    part = v("arc") * .003
    seen, glass = [], None
    for j, k in enumerate((1 + part, 1.0, 1 - part)):   # chaque couleur se plie un peu plus que la suivante, donc au bord seulement
        q = bend * k
        c, w = L.soft(v("flou").least(.01), None, (L.x - nx * q, L.y - ny * q))
        seen.append(rgb(net, c)[j])
        glass = glass or w
    c = net.xyz(*(q.v for q in seen))
    y = grey(net, L.lum(c))
    c = net.vec("MAXIMUM", net.vec("ADD", y, times(net, net.vec("SUBTRACT", c, y), 1 + (abs(v("force")) / 60).most(1) * .22)), (0, 0, 0))      # vues dans du verre, les couleurs sont plus franches
    clear = v("clair") * .01
    c, glass = net.vec("ADD", times(net, c, 1 - clear), grey(net, clear * .9)), glass + (1 - glass) * clear
    c, glass = brille(L, c, glass, d, e, nx, ny, Y / b)
    dark = v("ombre")
    shade = (1 - pave(X, Y - 16, a, b, r).span(-22, 40, True)) * dark * .0066
    touch = (1 - pave(X, Y - 2, a, b, r).span(-1, 7, True)) * dark * .0036        # l'ombre serrée, là où la plaque touche presque
    shade = 1 - (1 - shade) * (1 - touch)
    base, w = over(L, times(net, L.src, L.a), L.a, (0, 0, 0), shade * L.a)
    out = net.mix(inside.v, base, c)
    w = w + (glass - w) * inside
    return flat(net, out, w), w


def brille(L, c, w, d, e, nx, ny, haut):
    """La tranche accroche la lumière du côté de la lampe, et la renvoie en face ; entre les deux elle s'éteint"""
    net, v = L.net, L.v
    t, k = v("lumiere").rad(), v("reflet") * .01
    face = nx * t.sin() - ny * t.cos()
    vers, dos = face.least(0) ** 2.2, (face * -1).least(0) ** 3
    fil = d.span(-2.6, -1.5) * (1 - d.span(-1.1, 0)) + d.span(-6, -2, True) * .16
    dedans = (e ** 7) * (1 - d.span(-3, -1))
    glint = fil * (vers * .95 + dos * .55 + .07) + dedans * (vers * .3 + dos * .16)
    voile = (1 - haut.span(-1.05, .1, True)) * .03 * (1 - e ** 3)      # le ciel, à peine visible sur le plat
    creux = (e ** 4) * (dos * .5 + .13) * (1 - fil) * v("ombre") * .012
    c = times(net, c, 1 - creux.most(.8))
    light = (glint + voile) * k
    return net.vec("ADD", times(net, c, 1 - light.most(1) * .5), grey(net, light)), w.least(light.most(1))


def loupe(L):
    net, v = L.net, L.v
    X, Y, R = L.x - v("x"), L.y - v("y"), v("rayon").least(2)
    r, k, dark = dist(X, Y) / R, v("reflet") * .01, v("ombre") * .01
    inside = 1 - r.span(1 - 1.2 / R, 1)
    lens = r.most(1)
    zoom = 1 / (v("zoom") * .01).least(.05) - 1 + lens.span(.45, 1, True) ** 2 * v("courbe") * .0055
    irise, seen, w = lens ** 5 * v("courbe") * .0005, [], None
    for j, q in enumerate((-1, 0, 1)):                  # au bord d'une lentille, les couleurs se séparent
        c, a = L.at(L.x + X * (zoom + irise * q), L.y + Y * (zoom + irise * q), "CLIP")
        seen.append(rgb(net, c)[j])
        w = a if q == 0 or w is None else w
    c = times(net, net.xyz(*(q.v for q in seen)), 1 - lens.span(.72, 1, True) ** 2 * .5 * dark.least(.3))
    p, q = X / R, Y / R                                 # le reflet d'une fenêtre se courbe avec le verre
    bomb = 1 + (p * p + q * q) * .55
    glint = fenetre((p + .42 + q * .2) * bomb * 1.15, (q + .46 - p * .2) * bomb * 1.15) * .34
    low = (1 - abs(dist(p + .1, q + .12) - .8).span(0, .1, True)) * (p * .7 + q * .7).span(.35, .8, True) * .3
    light = (glint + low + rasant((1 - lens * lens).least(0).root(), 0) * .22) * k * inside
    c, w = net.vec("ADD", times(net, c, 1 - light.most(1) * .6), grey(net, light)), w.least(light.most(1))
    far = dist(X - R * .1, Y - R * .19) / R
    shade = (1 - far.span(.78, 1.4, True)) * dark * .8
    touch = (1 - (dist(X - R * .02, Y - R * .035) / R).span(1, 1.12, True)) * dark * .5
    shade = (1 - (1 - shade) * (1 - touch)) * (1 - inside)
    base = over(L, times(net, L.src, L.a), L.a, (0, 0, 0), shade)
    out, w = net.mix(inside.v, base[0], c), base[1] + (w - base[1]) * inside
    ring, tone = monture(v, X, Y, R)
    out, w = over(L, out, w, times(net, times(net, L.col("couleur"), tone), ring), ring)
    return flat(net, out, w), w


def monture(v, X, Y, R):
    """L'anneau de métal : un tore, qui renvoie le studio → (ce qu'il couvre, sa lumière)"""
    wide, far = v("monture").least(0) * .5, dist(X, Y).least(1)
    across = (far - R) / wide.least(.1)
    ring = (1 - abs(far - R).span(wide - .6, wide + .6)) * wide.over(.05)
    q = across.most(.97).least(-.97)
    q = q / (1 - q * q).root()                          # la pente du tore
    A, B, z = renvoi(q * X / far, q * Y / far)
    return ring, (studio(A, B, .28) * 1.5 + .1) * (1 - rasant(z, 0)) + rasant(z, 0) * 1.2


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
    k, dark = v("lumiere").rad(), v("ombre") * .01
    face = X * k.sin() * .78 - Y * k.cos() * .78 + Z * .62
    lit = face.span(-.2, 1.02) ** 1.35 * 1.32               # la nuit tombe en douceur, sans trait
    rebond = (Y * .8 + .2).least(0) * (1 - face.span(-.5, .4, True)) * .13        # le sol éclaire un peu le dessous
    c = times(net, c, 1 - dark + dark * (.035 + lit + rebond))
    A, B = turned(X, Y, (v("lumiere") * -1 - 40).rad())         # le studio suit la lampe
    A, B, z = renvoi(A / Z.least(.05), B / Z.least(.05))
    grande, tube = boites(A * .66 - .04, B * .66 - .06, .05)
    ciel = (B * -1).span(-.1, .7, True) * .3 + .05
    light = (grande * (.3 + (B * -1).span(.3, .95) * .42) + tube * .07 + ciel * rasant(z, .02) * 3) * v("reflet") * .014
    c, w = net.vec("ADD", times(net, c, 1 - (rasant(z, .02) * v("reflet") * .008).most(.8)), grey(net, light)), w.least(light.most(1))
    return flat(net, c, w), w * m


range_("verre", verre)
range_("loupe", loupe)
range_("sphere", sphere, decoupe=True)
