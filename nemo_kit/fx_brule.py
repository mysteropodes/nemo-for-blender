"""Papier brûlé, arrivé avec la 0.8.5 : le calque noircit, rougeoie puis disparaît, tache par tache."""
from . import fx_plus
from .fx_papier import noise
from .fx_plus import N, times


def left(net, v, x, y):
    """→ ce qu'il reste à brûler : 0 au bord du trou, 1 là où le papier est intact"""
    n = N(net, noise(net, x, y, v("taille").least(1), v("evolution") / 180, 6.0, .58)["Fac"])
    n = ((n - .5) * 2.1 + .5).least(0).most(1)
    wide = v("bord").least(1) * .008
    e = v("fin") * .01 * (1.02 + wide) - wide - .01     # à 0 rien n'est touché, à 100 tout est parti
    return (n - e) / wide


def cut(net, v, x, y):
    return left(net, v, x, y).span(0, .06, True)


def light(net, src, v, col, x, y, _opt):
    k = left(net, v, x, y)
    out = net.mix((1 - k.span(.3, 1, True)).v, src, col("charbon"))
    fire = (1 - k / .42).least(0).most(1) ** 2
    return net.vec("ADD", out, times(net, net.mix((fire * .5).v, col("feu"), (1, .8, .35, 1)), fire * v("force") * .02))


fx_plus.CUTS["brule"] = cut
fx_plus.LIGHTS["brule"] = light
