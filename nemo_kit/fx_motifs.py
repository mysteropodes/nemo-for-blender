"""Images faites de rien, arrivées avec la 0.8.5 : cellules, lignes de vitesse, champ d'étoiles."""
from . import fx_plus
from .fx_plus import N, dist, times
from .fx_remue import rand, tic, turning


def cells(net, src, v, col, x, y, opt):
    """Un germe par case, qui tourne sur place ; chaque point appartient au plus proche. Tout revient au même après un tour"""
    s, t, mess = v("taille").least(1), turning(net, v, .25) * fx_plus.TAU, v("hasard") * .005
    p, q = x / s, y / s
    cx, cy = p.floor(), q.floor()
    fx, fy, L = p - cx, q - cy, []
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            a, b, c = rand(net, cx + i, cy + j, 6.1)
            dx, dy = (t + a * fx_plus.TAU).sin() * mess + .5 + i - fx, (t + b * fx_plus.TAU).cos() * mess + .5 + j - fy
            L.append((dx, dy, dx * dx + dy * dy, c))
    low = L[0][2]
    for _x, _y, d, _c in L[1:]:
        low = low.most(d)
    mine = [d.under(low + 1e-6) for _x, _y, d, _c in L]
    pick = lambda n: sum((k * g[n] for k, g in zip(mine, L)), N(net, 0.0))
    mx, my = pick(0), pick(1)
    edge = N(net, 9.0)                                  # distance au mur : la moitié du chemin vers chaque voisin
    for dx, dy, d, _c in L:
        gap = dist(dx - mx, dy - my)
        edge = edge.most((d - low) / (gap.least(1e-3) * 2) + gap.under(2e-3) * 9)
    wide = v("bord") * .5
    wall = (1 - (edge * s).span(wide - .7, wide + .7)) * wide.over(.01)
    look = opt.get("look", 0)
    if look == 2:
        out = net.mix(wall.v, src, col("b"))
    elif look == 1:
        out = net.mix(wall.v, times(net, col("a"), pick(3) * 1.1 + .25), col("b"))
    else:
        out = net.mix(wall.least((low * 1.25).span(0, 1, True)).v, col("a"), col("b"))
    return net.mix((v("opacite") * .01).v, src, out)


def speed(net, src, v, col, x, y, _opt):
    """Des pointes qui visent le centre, retirées au sort plusieurs fois par seconde"""
    X, Y, n = x - v("x"), y - v("y"), v("n").round().least(3)
    d, turn = dist(X, Y).least(.01), (Y.op("ARCTAN2", X) / fx_plus.TAU + .5) * n
    a, b, c = rand(net, turn.floor() % n, tic(net, v("cadence")), 3.3)
    mess = v("hasard") * .01
    wide = v("largeur") * .01 * (1 - a * mess * .9)
    start = v("dedans").least(1) * (1 + (b - .35) * mess)
    off = abs(turn.fract() - .5 - (c - .5) * mess * (1 - wide)) * 2      # la ligne reste dans son secteur
    grown = wide * ((d - start) / start).least(0).most(1)
    aa = n / (d * 6.2832)
    on = (1 - off.span(grown - aa, grown + aa)) * (d - start).span(0, 2)
    return net.mix((on * v("opacite") * .01).v, src, col("couleur"))


def stars(net, src, v, col, x, y, _opt):
    """Quatre profondeurs d'étoiles, qui grandissent depuis le centre ; celle qui sort devant renaît au fond"""
    X, Y, gap, t, light = x - v("x"), y - v("y"), v("ecart").least(4), turning(net, v, .15), N(net, 0.0)
    for j in range(4):
        z = (t + j / 4).fract()
        s = gap * N(net, 2.0) ** (z * 3 - 1.2)
        p, q = X / s + j * 17.37 + 3.21, Y / s + j * 9.71 + 1.63
        a, b, c = rand(net, p.floor(), q.floor(), j + .5)
        d = dist(p.fract() - .3 - a * .4, q.fract() - .3 - b * .4) * s
        r = v("taille").least(.01) * (z * .85 + .15) * (c * .8 + .4) * .5
        glow = (1 - (d / (s * .3))).least(0) ** 2 * (1 / (1 + (d / r) ** 2)) * .45
        spot = 1 - d.span(r - .6, r + .6, True)
        light = light + (spot + glow) * (z * 3.14159).sin() * c.over(.25) * (r * 1.5).most(1)
    return net.vec("ADD", src, times(net, col("couleur"), light * v("force") * .01))


fx_plus.LIGHTS.update(cells=cells, speed=speed, stars=stars)
