"""Les fractales géométriques : une figure se copie dans ses propres coins, encore et encore. Au lieu de poser des milliers de copies, chaque point est replié vers la première, puis agrandi.
Une étape entamée se fond dans la suivante : le nombre d'étapes s'anime sans à-coup."""
import math
from .fx_plus import TAU, dist, times, turned
from .fract_noeuds import angle, exp, lit, pose, range_, tours

ETAPES = 10
TAPIS, KOCH, ARBRE, LIBRE = 5, 6, 7, 8
# figure → (côtés, réduction, une copie au milieu)
COINS = {0: (3, 2.0, 0), 1: (5, 2.618, 0), 2: (6, 3.0, 1), 3: (4, 3.0, 1), 4: (4, 3.0, 0)}
DROIT = {0: -90, 1: -90, 2: -90, 3: 0, 4: 45}           # la pointe vers le haut


def part(etapes, rang):
    """Ce qui est déjà fait de cette étape, de 0 à 1"""
    return (etapes - rang).least(0).most(1)


def mele(net, k, a, b):
    return net("ShaderNodeMix", {0: k.v, 4: a, 5: b}, data_type="VECTOR").outputs[1]


def coins(F, x, y):
    """Une copie dans chaque coin d'un polygone → (distance au bord, de quoi placer la couleur)"""
    net, v, f = F.net, F.v, F.opt["figure"]
    if f == LIBRE:
        n, s, coeur = v("branches").round().least(3), v("echelle").least(1.05), F.opt["coeur"]
    else:
        n, s, coeur = F.n(COINS[f][0]), F.n(COINS[f][1]), COINS[f][2]
    demi, loin = math.pi / n, dist(x, y) * .4
    x, y = turned(x, y, F.n(math.radians(DROIT.get(f, -90) * -1)))

    def secteur(x, y):
        """Le coin le plus proche vient à droite"""
        r, a = dist(x, y), (angle((x, y)) + demi) % (demi * 2) - demi
        return r * a.cos(), r * a.sin()

    def step(rang, s_):
        q, t = lit(net, s_["P"]), lit(net, s_["T"])
        k = part(v("etapes"), rang)
        X, Y = secteur(q[0], q[1])
        dehors = X.over((s - 1) / (s * 2)) if coeur else F.n(1)
        nx, ny = X * s - (s - 1) * dehors, Y * s
        nx, ny = turned(nx, ny, v("angle").rad())
        new = pose(net, nx, ny, q[2] * s)
        c = pose(net, t[0].most(dist(nx, ny) + (1 - k) * 9), t[1] + (1 - dehors) * k / (rang + 1), 0)
        return {"P": mele(net, k, s_["P"], new), "T": c}
    out = tours(net, ETAPES, {"P": ("VECTOR", pose(net, x, y, 1)), "T": ("VECTOR", pose(net, 9, 0, 0))}, step)
    q, t = lit(net, out["P"]), lit(net, out["T"])
    X, Y = secteur(q[0], q[1])
    return (X * demi.cos() + abs(Y) * demi.sin() - demi.cos()) / q[2], t[0] * .6 + t[1] + .2 + loin


def tapis(F, x, y):
    """Un carré percé en son milieu ; les huit carrés qui restent, percés à leur tour"""
    net, v = F.net, F.v

    def step(rang, s):
        q, t = lit(net, s["P"]), lit(net, s["T"])
        k = part(v("etapes"), rang)
        trou = (F.n(1 / 3) * k - abs(q[0]).least(abs(q[1]))) / q[2]
        cell = [q[j] * 3 - (q[j] * 1.5).round().most(1).least(-1) * 2 for j in (0, 1)]
        cell = turned(*cell, v("angle").rad())
        c = pose(net, t[0].least(trou), t[1].least(trou.over(t[0]) * (rang + 1)), 0)
        return {"P": mele(net, k.over(0), s["P"], pose(net, *cell, q[2] * 3)), "T": mele(net, k.over(0), s["T"], c)}
    bord = abs(x).least(abs(y)) - 1
    out = tours(net, 7, {"P": ("VECTOR", pose(net, x, y, 1)), "T": ("VECTOR", pose(net, bord, 0, 0))}, step)
    t, q = lit(net, out["T"]), lit(net, out["P"])
    return t[0], dist(x, y) * .5 + dist(q[0], q[1]) * .12 + .2


def koch(F, x, y):
    """Le flocon : chaque côté se plie en deux bosses, et chaque bosse de même"""
    net, v = F.net, F.v
    x, y = abs(x) * .62, y * -.62
    y = y + math.tan(5 / 6 * math.pi) * .5
    a = 5 / 6 * math.pi
    d = ((x - .5) * math.sin(a) + y * math.cos(a)).least(0) * 2
    x, y = x - d * math.sin(a), y - d * math.cos(a)
    a = (v("angle") + 60).least(5).most(88).rad()       # la pente des bosses : 60° pour le flocon
    sa, ca, s_ = (a * .5).cos(), -(a * .5).sin(), (a.cos() + 1) * 2

    def step(rang, s):
        q, t = lit(net, s["P"]), lit(net, s["T"])
        k = part(v("etapes"), rang)
        X = abs(q[0] * s_ - s_ * .5) - (s_ * .5 - 1)
        Y = q[1] * s_
        d = (X * sa + Y * ca).most(0) * 2
        new = pose(net, X - d * sa, Y - d * ca, q[2] * s_)
        return {"P": mele(net, k, s["P"], new), "T": pose(net, t[0] + abs(d) * k / q[2], 0, 0)}
    out = tours(net, 8, {"P": ("VECTOR", pose(net, x + .5, y, 1)), "T": ("VECTOR", pose(net, 0, 0, 0))}, step)
    q, t = lit(net, out["P"]), lit(net, out["T"])
    X = q[0] - q[0].most(1).least(0)
    d = dist(X, q[1]) / q[2]
    signe = 1 - q[1].over(0) * 2
    return d * signe * -1 / .62, t[0] + d * 2 + .2


def arbre(F, x, y):
    """Un tronc, deux branches au bout, deux autres au bout de chacune"""
    net, v = F.net, F.v
    k_, ouvre = (v("rameau") * .01).most(.95).least(.2), v("ouvre").rad()
    vent = (F.tour("bvite", .25) * TAU)

    def step(rang, s):
        q, t = lit(net, s["P"]), lit(net, s["T"])
        on = part(v("etapes") + 1, rang)                # zéro étape : le tronc seul
        X, Y = q[0], q[1]
        bout = Y.most(0).least(-on)                     # du pied (0) au bout (-1), y vers le bas
        d = (dist(X, Y - bout) - .05 * (1 + bout * .35)) / q[2] + (1 - on.over(0)) * 9
        sway = (vent + rang * .7).sin() * v("balance") * .0016
        X, Y = turned(X, Y + 1, sway)
        X, Y = turned(abs(X), Y, -ouvre)
        near = d.under(t[0])
        new = pose(net, X / k_, Y / k_, q[2] / k_)
        return {"P": new, "T": pose(net, t[0].most(d), t[1] + (rang - t[1]) * near, 0)}
    out = tours(net, ETAPES + 1, {"P": ("VECTOR", pose(net, x * 1.75, y * 1.75 - 1.4, 1)), "T": ("VECTOR", pose(net, 99, 0, 0))}, step)
    t = lit(net, out["T"])
    return t[0] / 1.75, t[1] * .09 + .3


def fracgeo(F):
    net, v, f = F.net, F.v, F.opt["figure"]
    u = v("taille").least(1) * F.n(2) ** v("zoom")
    x, y = F.place()
    d, k = {TAPIS: tapis, KOCH: koch, ARBRE: arbre}.get(f, coins)(F, x / u, y / u)
    d = d * u                                           # en pixels
    plein = 1 - d.span(-.5, .5)
    trait = 1 - abs(d).span(v("epais") * .5 - .5, v("epais") * .5 + .5)
    vu = (plein, trait, plein.least(trait))[F.opt["trait"]]
    c = F.palette(k)
    if F.opt["trait"] == 2:
        c = net.mix((plein * (1 - trait) * .55).v, c, (0, 0, 0, 1))
    halo = exp(-(d.least(0)) / (u * .045)) * v("halo") * .0055
    fond = v("fond") * .01
    under = net.vec("ADD", times(net, F.col("papier"), fond), times(net, c, halo))
    vide = fond.least(halo.most(1))
    return F.sortie(net.mix(vu.v, times(net, under, 1 / vide.least(.001)), c), vu + (1 - vu) * vide)


range_("fracgeo", fracgeo)
