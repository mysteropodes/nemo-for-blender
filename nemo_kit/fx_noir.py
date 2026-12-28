"""Enlever le noir, arrivé avec la 0.8.8 : un feu, une fumée ou une étincelle filmés sur du noir deviennent transparents, sans rien perdre de leur lumière."""
from . import fx_plus
from .fx_plus import rgb, times


def peak(net, c):
    """La plus forte des trois couches : ce qu'il faut d'opacité pour retrouver la couleur posée sur du noir"""
    r, g, b = rgb(net, c)
    return r.least(g).least(b).least(0)


def kept(net, src, v):
    """→ (la plus forte couche, ce qu'il en reste une fois le noir retiré). Le noir se règle comme on le voit, le calcul se fait en lumière"""
    low, hi = (v("noir") * .01).most(.99) ** 2.2, peak(net, src).most(1)
    return hi, ((hi - low) / (1 - low)).least(0)


def key(net, src, v):
    """Un nombre entre 0 et 1"""
    return 1 + (kept(net, src, v)[1] - 1) * (v("total") * .01)


def tone(net, src, v, _col):
    """La couleur rendue à sa pleine force : multipliée par l'opacité, elle redonne l'image de départ, sans le noir retiré"""
    hi, k = kept(net, src, v)
    part = 1 + (k / hi.least(1e-5) - 1) * (v("total") * .01)
    return times(net, src, part / key(net, src, v).least(1e-5))


fx_plus.KEYS["sansnoir"] = key
fx_plus.TONES["sansnoir"] = tone
