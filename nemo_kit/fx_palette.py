"""Couleurs arrivées avec la 0.8.5 : mélangeur de couches, couleurs en cycle, dégradé fluide."""
from . import fx_plus
from .fx_plus import N, lum, rgb, seen, times
from .fx_remue import turning


def shown(net, c):
    """La couleur telle qu'on la voit, jamais négative"""
    return net.vec("MAXIMUM", seen(net, net.vec("MAXIMUM", c, (0, 0, 0))), (0, 0, 0))


def blend(net, L):
    """[(poids, couleur)] → leur somme, comme on la voit"""
    out = None
    for k, c in L:
        c = times(net, c, k)
        out = c if out is None else net.vec("ADD", out, c)
    return out


def mixer(net, src, v, col):
    c = rgb(net, shown(net, src))
    out = [sum((c[j] * v(to + "rvb"[j]) * .01 for j in range(3)), N(net, 0.0)).least(0) for to in "rvb"]
    return seen(net, net.xyz(*(q.v for q in out)), True)


def palette(net, src, v, col):
    """La clarté choisit la place dans une ronde de cinq couleurs ; la phase fait tourner la ronde"""
    at = lum(net, src).most(1) * v("tours") * 4 + v("phase") / 72
    soft = (v("net") * .005).least(.002)
    at = at.floor() + at.fract().span(.5 - soft, .5 + soft)
    near = lambda j: (1 - abs((at - j + 2.5) % 5.0 - 2.5)).least(0)
    out = blend(net, [(near(j), shown(net, col(f"c{j + 1}"))) for j in range(5)])
    return net.mix((v("melange") * .01).v, seen(net, out, True), src)


def fluide(net, src, v, col, x, y, _opt):
    """Quatre taches qui tournent lentement ; chaque point prend un peu de chacune, d'autant plus qu'elle est proche. Tout revient au même après un tour"""
    s, t, k = v("taille").least(1), turning(net, v, .08) * fx_plus.TAU, v("remous") * .01
    X, Y = (x - v("x")) / s, (y - v("y")) / s
    for n in (1, 2):                                    # le liquide se tord sur lui-même
        X = X + (Y * (2.3 * n) + t * n + 1.7).sin() * k * (.34 / n)
        Y = Y + (X * (2.1 * n) - t * n + .4).cos() * k * (.34 / n)
    L = []
    for key, px, py, a, b, r in (("a", -.62, -.42, 1, 1, .3), ("b", .6, -.36, 1, 2, .26), ("c", -.45, .55, 2, 1, .24), ("d", .55, .5, 1, 1, .34)):
        dx, dy = X - px - (t * a + px * 5).sin() * r, Y - py - (t * b + py * 7).cos() * r
        L.append((1 / (dx * dx + dy * dy + .05) ** 1.7, col(key)))
    total = sum((w for w, _c in L), N(net, 0.0))
    out = seen(net, blend(net, [(w / total, shown(net, c)) for w, c in L]), True)
    return net.mix((v("opacite") * .01).v, src, out)


fx_plus.TONES.update(mixer=mixer, palette=palette)
fx_plus.LIGHTS["fluide"] = fluide
