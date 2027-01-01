"""Les fractales en volume : un rayon part de l'œil et avance, à chaque pas, de la distance qui le sépare de la forme. Il la touche, ou la manque"""
import math
from .fx_plus import TAU, dist, times, turned
from .fract_noeuds import angle, exp, lit, log, pose, range_, tours

BULBE, BOITE, MENGER, PYRAMIDE, JULIA, TEMPLE = range(6)
TAILLE = {BULBE: 1.0, BOITE: 1.0, MENGER: .82, PYRAMIDE: .82, JULIA: 1.15, TEMPLE: .85}       # pour que toutes tiennent dans la même vue
REPETE = {BULBE: 7, BOITE: 10, MENGER: 6, PYRAMIDE: 9, JULIA: 9, TEMPLE: 8}


def longueur(p):
    return (p[0] * p[0] + p[1] * p[1] + p[2] * p[2]).root()


class Volume:
    """La distance d'un point à la forme choisie"""

    def __init__(self, F):
        self.F, self.net, self.figure = F, F.net, F.opt["figure"]
        v = F.v
        self.t = v("coupe").rad() + F.tour("cvite", .1) * TAU
        self.pli, self.etapes = v("pli").rad(), v("etapes")

    def distance(self, p):
        """→ (distance, de quoi placer la couleur)"""
        k = TAILLE[self.figure]
        if self.figure == BOITE:                        # sa taille dépend de son pli
            s = self.F.v("echelle").least(1.05)
            k = (s - 1) / (s + 1) * .46
        d, c = {BULBE: self.bulbe, BOITE: self.boite, MENGER: self.menger, PYRAMIDE: self.pyramide, JULIA: self.julia, TEMPLE: self.temple}[self.figure](tuple(q / k for q in p))
        return d * k, c

    def boucle(self, dep, step):
        """Une étape entamée compte pour sa part"""
        net = self.net

        def one(rang, s):
            k = (self.etapes - rang).least(0).most(1)
            new = step(rang, s, k)
            return {n: net("ShaderNodeMix", {0: k.v, 4: s[n], 5: new[n]}, data_type="VECTOR").outputs[1] for n in new}
        return tours(net, REPETE[self.figure], {n: ("VECTOR", v) for n, v in dep.items()}, one)

    def bulbe(self, p):
        net, n = self.net, self.F.v("expo").least(1.5)

        def step(_r, s, _k):
            z, e = lit(net, s["P"]), lit(net, s["E"])
            r = longueur(z)
            go = r.under(1.6)                           # parti : il ne bouge plus
            a, b = (z[2] / r.least(1e-6)).most(1).least(-1).op("ARCCOSINE") * n + self.t, angle((z[0], z[1])) * n + self.pli
            rn = r.most(1.6) ** n
            new = rn * a.sin() * b.cos() + p[0], rn * a.sin() * b.sin() + p[1], rn * a.cos() + p[2]
            mix = lambda o, w: o + (w - o) * go
            return {"P": pose(net, *(mix(o, w) for o, w in zip(z, new))), "E": pose(net, mix(e[0], r.most(1.6) ** (n - 1) * n * e[0] + 1), e[1].most(r), 0)}
        s = self.boucle({"P": pose(net, *p), "E": pose(net, 1, 9, 0)}, step)
        r, e = longueur(lit(net, s["P"])), lit(net, s["E"])
        return log(r.least(1e-4)) * r * .5 / e[0], e[1]

    def boite(self, p):
        net, ech = self.net, self.F.v("echelle").least(1.05)

        def step(_r, s, _k):
            z, e = lit(net, s["P"]), lit(net, s["E"])
            a = [q.most(1).least(-1) * 2 - q for q in z]
            a[0], a[1] = turned(a[0], a[1], self.pli)
            r2 = a[0] * a[0] + a[1] * a[1] + a[2] * a[2]
            m = (self.t.cos() * .15 + .4) ** 2
            k = (1 / r2.least(m)).least(1) * ech
            return {"P": pose(net, *(q * k + o for q, o in zip(a, p))), "E": pose(net, e[0] * k + 1, e[1].most(r2), 0)}
        s = self.boucle({"P": pose(net, *p), "E": pose(net, 1, 9, 0)}, step)
        e = lit(net, s["E"])
        return (longueur(lit(net, s["P"])) - 2) / e[0] * .9, e[1].root()

    def menger(self, p):
        net = self.net
        cube = [abs(q) - 1 for q in p]
        d0 = cube[0].least(cube[1]).least(cube[2])

        def step(rang, s, _k):
            z, e = lit(net, s["P"]), lit(net, s["E"])
            a = [(q * .5 + .5).fract() * 2 - 1 for q in z]
            a[0], a[1] = turned(a[0], a[1], self.pli)
            r = [abs(1 - abs(q) * (3 + self.t.sin() * .4)) for q in a]
            da, db, dc = r[0].least(r[1]), r[1].least(r[2]), r[2].least(r[0])
            c = (da.most(db).most(dc) - 1) / (e[2] * 3)
            return {"P": pose(net, *(q * 3 for q in a)), "E": pose(net, e[0].least(c), e[1] + c.over(e[0]) * (rang + 1 - e[1]), e[2] * 3)}
        s = self.boucle({"P": pose(net, *p), "E": pose(net, d0, 0, 1)}, step)
        e = lit(net, s["E"])
        return e[0], e[1] * .17 + .3

    def pyramide(self, p):
        net, (x, y, w) = self.net, p
        w = w + .35                                     # la pointe en haut
        p = x * .7071 + y * .4082 + w * .5774, y * .4082 - x * .7071 + w * .5774, w * .5774 - y * .8165

        def step(_r, s, _k):
            z, e = lit(net, s["P"]), lit(net, s["E"])
            x, y, w = z
            for a, b in ((0, 1), (0, 2), (1, 2)):       # plier vers le sommet (1, 1, 1)
                q = [x, y, w]
                m = (q[a] + q[b]).most(0)
                q[a], q[b] = q[a] - m, q[b] - m
                x, y, w = q
            x, y = turned(x, y, self.pli)
            y, w = turned(y, w, self.t)
            new = x * 2 - 1, y * 2 - 1, w * 2 - 1
            return {"P": pose(net, *new), "E": pose(net, e[0] * 2, e[1].most(longueur(new)), 0)}
        s = self.boucle({"P": pose(net, *p), "E": pose(net, 1, 9, 0)}, step)
        z, e = lit(net, s["P"]), lit(net, s["E"])
        faces = (-z[0] - z[1] - z[2]).least(z[0] + z[1] - z[2]).least(z[0] - z[1] + z[2]).least(z[1] + z[2] - z[0])
        return (faces - 1) / 1.7321 / e[0], e[1] * .7

    def julia(self, p):
        """Des nombres à quatre dimensions ; on en voit une tranche"""
        net, t = self.net, self.t
        c = -.2 + t.sin() * .12, .6 + t.cos() * .08, self.pli.sin() * .3 + .2, self.F.n(-.1)

        def step(_r, s, _k):
            z, e = lit(net, s["P"]), lit(net, s["E"])
            m = z[0] * z[0] + z[1] * z[1] + z[2] * z[2] + e[2] * e[2]
            go = m.under(16)
            new = z[0] * z[0] - z[1] * z[1] - z[2] * z[2] - e[2] * e[2] + c[0], z[0] * z[1] * 2 + c[1], z[0] * z[2] * 2 + c[2], z[0] * e[2] * 2 + c[3]
            mix = lambda o, w: o + (w - o) * go
            return {"P": pose(net, *(mix(o, w) for o, w in zip(z, new))), "E": pose(net, mix(e[0], e[0] * m.root() * 2), e[1].most(m), mix(e[2], new[3]))}
        s = self.boucle({"P": pose(net, *p), "E": pose(net, 1, 9, 0)}, step)
        z, e = lit(net, s["P"]), lit(net, s["E"])
        r = (z[0] * z[0] + z[1] * z[1] + z[2] * z[2] + e[2] * e[2]).root()
        return log(r.least(1e-4)) * r * .5 / e[0], e[1].root() * 1.2

    def temple(self, p):
        net, ech = self.net, self.F.v("echelle").least(1.05)

        def step(_r, s, _k):
            z, e = lit(net, s["P"]), lit(net, s["E"])
            a = [abs(q) for q in z]
            a[0], a[1] = turned(a[0], a[1], self.pli)
            x, y, w = a[0].least(a[1]), a[0].most(a[1]), a[2]
            x, w = x.least(w), x.most(w)
            new = x * ech - (ech - 1), y * ech - (ech - 1) * .8, w * ech - (ech - 1) * (.45 + self.t.sin() * .25)
            return {"P": pose(net, *new), "E": pose(net, e[0] * ech, e[1].most(longueur(new)), 0)}
        s = self.boucle({"P": pose(net, *p), "E": pose(net, 1, 9, 0)}, step)
        z, e = lit(net, s["P"]), lit(net, s["E"])
        b = [abs(q) - 1 for q in z]
        return b[0].least(b[1]).least(b[2]) / e[0], e[1] * .8


def oeil(F):
    """→ (d'où part le rayon, sa direction, f qui fait tourner la lumière avec la vue, la taille d'un pixel)"""
    v = F.v
    px = 1.25 / (v("taille").least(1) * F.n(2) ** v("zoom"))
    x, y = F.place()
    x, y = x * px, y * px
    k = (v("perspective") * .01).least(0) * .36         # 0 : sans perspective
    loin = 3.2
    a, b = v("tourne").rad() + F.heure * v("tvite") / 60 * TAU, v("incline").rad()

    def monde(p):                                       # de l'écran (x à droite, y vers le bas, z vers le fond) à la forme (z en haut)
        y_, z_ = turned(p[1], p[2], -b)
        x_, w_ = turned(p[0], z_, a)
        return x_, w_, -y_
    o = monde((x * (1 - k * loin), y * (1 - k * loin), F.n(-loin)))
    d = x * k, y * k, F.n(1)
    n = longueur(d)
    return o, monde(tuple(q / n for q in d)), monde, px


def frac3d(F):
    net, v, V = F.net, F.v, Volume(F)
    o, d, monde, px = oeil(F)
    r0 = 2.0                                            # la forme tient dans une boule : on part de son bord
    b = o[0] * d[0] + o[1] * d[1] + o[2] * d[2]
    h = b * b - (o[0] * o[0] + o[1] * o[1] + o[2] * o[2] - r0 * r0)
    debut, fin_ = (-b - h.least(0).root()).least(0), -b + h.least(0).root()
    net_ = (px * .55).least(2e-5)

    def step(rang, s):
        q = lit(net, s["M"])
        D, c = V.distance(tuple(a + e * q[0] for a, e in zip(o, d)))
        touche = D.under(net_)
        go = (1 - touche) * q[0].under(fin_) * h.over(0)
        return {"M": pose(net, q[0] + D.most(.5) * go, q[1] + go, q[2].most(D / px))}
    m = lit(net, tours(net, F.finesse, {"M": ("VECTOR", pose(net, debut, 0, 999))}, step)["M"])
    p = tuple(a + e * m[0] for a, e in zip(o, d))
    d0, teinte = V.distance(p)
    vu = d0.under((px * 3).least(1e-4)) * m[0].under(fin_) * h.over(0)
    e = (px * .8).least(4e-4)
    gx, gy, gz = (V.distance(tuple(q + (e if j == k else 0) for j, q in enumerate(p)))[0] - d0 for k in range(3))
    long = (gx * gx + gy * gy + gz * gz).root().least(1e-9)
    n = gx / long, gy / long, gz / long
    c = eclaire(F, n, d, monde, F.palette(teinte * .8), m[1] / F.finesse)
    halo = exp(-m[2] * px * 9) * v("halo") * .01 * (1 - vu) * h.span(0, 1.5, True)
    fond = v("fond") * .01
    under = net.vec("ADD", times(net, F.col("papier"), fond), times(net, F.col("chalo"), halo * .6))
    vide = fond.least((halo * .6).most(1))
    return F.sortie(net.mix(vu.v, times(net, under, 1 / vide.least(.001)), c), vu + (1 - vu) * vide)


def eclaire(F, n, d, monde, c, pas):
    """Une lampe, le ciel en face, l'ombre des creux et un reflet. pas : plus le rayon a hésité, plus l'endroit est creux"""
    net, v = F.net, F.v
    a, h = v("lumiere").rad(), v("haut").rad()
    L = monde((a.sin() * h.cos(), -h.sin(), -(a.cos() * h.cos())))
    dot = lambda p, q: p[0] * q[0] + p[1] * q[1] + p[2] * q[2]
    lampe = dot(n, L).least(0)
    creux = exp(-(pas ** 1.3) * v("creux") * .034)
    ciel = n[2] * .5 + .5
    face = dot(n, d)
    half = tuple(q - e for q, e in zip(L, d))
    k = longueur(half).least(1e-4)
    brille = (dot(n, tuple(q / k for q in half)).least(0) ** 42) * v("reflet") * .012 * lampe.over(0)
    bord = (1 + face).least(0).most(1) ** 3 * .35
    force = v("force") * .01
    out = times(net, c, (lampe * 1.25 + ciel * .3 + .08 + bord) * creux * force)
    return net.vec("ADD", out, times(net, (1, 1, 1), brille * creux * force))


range_("frac3d", frac3d)
