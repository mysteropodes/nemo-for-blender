"""Les fractales de cercles : chaque point se retourne dans un cercle (le dedans passe dehors), se replie, et recommence"""
from .fx_plus import dist, times
from .fract_noeuds import exp, lit, pose, range_, tours


def bulles(F, x, y):
    """Le joint de cercles d'Apollonius, coupé à une hauteur qui peut bouger"""
    net, v = F.net, F.v
    z = (v("coupe") / 360 + F.tour("cvite", .02)) * 2

    def step(_rang, s):
        q, t = lit(net, s["P"]), lit(net, s["T"])
        a = [((q[j] * .5 + .5).fract() * 2 - 1) for j in range(3)]
        r2 = a[0] * a[0] + a[1] * a[1] + a[2] * a[2]
        k = v("force") / r2.least(1e-5)
        return {"P": pose(net, a[0] * k, a[1] * k, a[2] * k), "T": pose(net, t[0] * k, t[1].most(r2), t[2] + exp(-r2 * 3))}
    out = tours(net, F.finesse, {"P": ("VECTOR", pose(net, x, y, z)), "T": ("VECTOR", pose(net, 1, 9, 0))}, step)
    q, t = lit(net, out["P"]), lit(net, out["T"])
    d = abs(q[1]).most(abs(q[0])) * .5 / t[0]
    return d, t[1], t[2]


def dentelle(F, x, y):
    """Se replier, s'inverser, se décaler : le voyage d'un point dessine des voiles"""
    net, v = F.net, F.v
    t_ = (v("coupe") / 360 + F.tour("cvite", .02)) * 6.2832

    def step(_rang, s):
        q, t = lit(net, s["P"]), lit(net, s["T"])
        r2 = (q[0] * q[0] + q[1] * q[1] + q[2] * q[2]).least(1e-4)
        a = abs(q[0]) / r2 - v("kx"), abs(q[1]) / r2 - v("ky"), abs(q[2]) / r2 - .45
        m = (a[0] * a[0] + a[1] * a[1] + a[2] * a[2]).root()
        return {"P": pose(net, *a), "T": pose(net, t[0] + exp(-abs(m - t[1]) * 4), m, t[2].most(m))}
    out = tours(net, F.finesse + 6, {"P": ("VECTOR", pose(net, x, y, t_.sin() * .18 + .5)), "T": ("VECTOR", pose(net, 0, 0, 9))}, step)
    return lit(net, out["T"])


def apollon(F):
    net, v, f = F.net, F.v, F.opt["figure"]
    px = F.echelle()
    x, y = F.place()
    x, y = v("re") + x * px, v("im") + y * px
    eclat, fond = v("eclat") * .01, v("fond") * .01
    if f == 0:
        d, near, somme = bulles(F, x, y)
        d = d / px
        c = times(net, F.palette(near * .8 + somme * .06), .3 + near.most(1) * .9 * eclat)
        line = d.span(v("epais") * .5 - .4, v("epais") * .5 + .6)
        return F.sortie(net.mix(line.v, F.col("fil"), c), fond.least(line))
    somme, _m, near = dentelle(F, x, y)
    k = somme / (F.finesse + 6)
    if f == 1:
        light = (k * 1.9) ** 2.2 * 1.5 * eclat
        c = times(net, F.palette(k * 1.6 + near * .25), light)
    else:
        light = ((k * 2.0) ** 5 * 2.2 + exp(-near * 9) * .5) * eclat      # des nuages, et des étoiles là où un point passe près du centre
        c = net.vec("ADD", times(net, F.palette(k * 1.1), light), times(net, (1, 1, 1), (light - .8).least(0) * .35))
    plus = net.vec("ADD", times(net, F.col("papier"), fond), c)
    vu = fond.least((light * 1.2).most(1))
    return F.sortie(times(net, plus, 1 / vu.least(.001)), vu)


range_("apollon", apollon)
