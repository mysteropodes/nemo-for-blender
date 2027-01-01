"""Les fractales qui comptent combien de tours il faut pour s'échapper, ou pour arriver : Mandelbrot, Julia et leurs cousines, Newton, Lyapounov"""
import math
from .fx_plus import N, TAU, dist, times
from .fract_noeuds import angle, carre, divise, exp, fois, lit, log, pose, puissance, range_, tours
from .fract_table import GRAINES, LIEUX, MILIEUX, SUITES

MANDELBROT, BATEAU, TRICORNE, CELTIQUE, BUFFLE, PERPENDICULAIRE, PHENIX, LAMBDA, SINUS, AIMANT = range(10)
DOUCES, SOIE, CROIX, ANNEAUX, PERLES, PHOTO = range(6)
LOIN = 16.0                                             # au-delà de ce rayon, un point s'échappe


class Ensemble:
    """Une formule z → f(z) + c, et ce qu'on retient du voyage d'un point"""

    def __init__(self, F):
        self.F, self.net, o = F, F.net, F.opt
        self.formule, self.julia = o["formule"], o["julia"]
        d = o["degre"] if self.formule < LAMBDA else 0
        self.degre = F.v("expo").least(1.05) if d == 6 else (2, 3, 4, 5, 6, 8)[d]
        self.lent = self.formule >= LAMBDA              # pas une puissance : le passage d'une bande à l'autre se mesure autrement
        self.couleurs, self.px = o["couleurs"], F.echelle()
        # au zoom fort, les nombres de la carte graphique n'ont plus assez de chiffres : on suit un point de référence, et l'écart à ce point
        self.profond = self.formule == MANDELBROT and self.degre == 2
        entier = (0, 0) if self.julia else MILIEUX[self.formule]
        vise = None if self.julia or self.formule else LIEUX[o["lieu"]][1]      # les lieux connus sont ceux de Mandelbrot
        self.centre = (F.v("re"), F.v("im")) if o["lieu"] == 1 else tuple(F.n(q) for q in vise or entier)
        if self.julia:
            c = None if self.formule else GRAINES[o["graines"]][1]
            c = tuple(F.n(q) for q in c) if c else (F.v("cr"), F.v("ci"))
            t, r = F.tour("dvite", .1) * TAU, F.v("danse") * .0008
            self.c = c[0] + r * t.cos() - r, c[1] + r * t.sin()

    def suivant(self, z, c, avant):
        f, n = self.formule, self.degre
        if f == LAMBDA:
            return fois(c, fois(z, (1 - z[0], -z[1])))
        if f == SINUS:
            up, down = exp(z[1].most(20).least(-20)), exp((-z[1]).most(20).least(-20))
            return fois(c, (z[0].sin() * (up + down) * .5, z[0].cos() * (up - down) * .5))
        if f == AIMANT:
            a = carre(z)
            return carre(divise((a[0] + c[0] - 1, a[1] + c[1]), (z[0] * 2 + c[0] - 2, z[1] * 2 + c[1])))
        w = {BATEAU: lambda: (abs(z[0]), abs(z[1])), TRICORNE: lambda: (z[0], -z[1]), PERPENDICULAIRE: lambda: (abs(z[0]), -z[1])}.get(f, lambda: z)()
        x, y = puissance(w, n)
        if f in (CELTIQUE, BUFFLE):
            x, y = abs(x), abs(y) if f == BUFFLE else y
        if f == PHENIX:
            k = self.F.v("memoire") * .01
            x, y = x + avant[0] * k, y + avant[1] * k
        return x + c[0], y + c[1]

    def voyage(self, x, y, tout=True):
        """x, y en pixels depuis le centre de la vue → {ce qu'on a retenu}"""
        net, n = self.net, self.F.n
        dx, dy = x * self.px, y * self.px
        ici = self.centre[0] + dx, self.centre[1] + dy
        zero = n(0), n(0)
        c = self.c if self.julia else ici
        if self.profond:
            z0, d0, dc = (self.centre, (dx, dy), zero) if self.julia else (zero, zero, (dx, dy))
            c = self.c if self.julia else self.centre
            dep = {"Z": ("VECTOR", pose(net, *z0)), "D": ("VECTOR", pose(net, *d0))}
        else:
            z0 = ici if self.julia else {LAMBDA: (n(.5), n(0)), SINUS: (n(math.pi / 2), n(0))}.get(self.formule, zero)
            dep = {"Z": ("VECTOR", pose(net, *z0))}
            if self.formule == PHENIX:
                dep["P"] = ("VECTOR", pose(net, 0, 0))
        retenu = self.retient(tout)
        dep |= retenu and {k: (g, v) for k, (g, v) in retenu.items()}

        def step(rang, s):
            Z = lit(net, s["Z"])
            tour = Z[2]
            if self.profond:
                D = lit(net, s["D"])
                a = carre_ecart(D, Z)
                d2 = a[0] + dc[0], a[1] + dc[1]
                r = carre(Z)
                r = r[0] + c[0], r[1] + c[1]
                z, z2 = (Z[0] + D[0], Z[1] + D[1]), (r[0] + d2[0], r[1] + d2[1])
                e = z2[0] - z0[0], z2[1] - z0[1]        # l'écart dépasse le point lui-même : on repart du début de la référence
                again = (e[0] * e[0] + e[1] * e[1]).under(d2[0] * d2[0] + d2[1] * d2[1])
            else:
                z, avant = (Z[0], Z[1]), lit(net, s["P"]) if "P" in s else None
                z2 = self.suivant(z, c, avant)
            go = (z[0] * z[0] + z[1] * z[1]).under(LOIN ** 2)      # parti : il ne bouge plus
            out = self.note(s, z, z2, rang, go) if retenu else {}
            for v in out.values():                      # ce qu'on note entre, sans rien changer, dans le compte des tours : Cycles le calcule alors à mesure au lieu de tout garder
                tour = tour + (v if isinstance(v, N) else lit(net, v)[0]) * 1e-30
            keep = lambda old, new: net("ShaderNodeMix", {0: go.v, 4: old, 5: new}, data_type="VECTOR").outputs[1]
            if self.profond:
                new = net("ShaderNodeMix", {0: again.v, 4: pose(net, *r, tour + 1), 5: pose(net, *z0, tour + 1)}, data_type="VECTOR").outputs[1]
                out["Z"] = keep(s["Z"], new)
                out["D"] = keep(s["D"], net("ShaderNodeMix", {0: again.v, 4: pose(net, *d2), 5: pose(net, *e)}, data_type="VECTOR").outputs[1])
            else:
                out["Z"] = keep(s["Z"], pose(net, *z2, tour + 1))
                if "P" in s:
                    out["P"] = pose(net, *z)
            return out
        s = tours(net, self.F.finesse, dep, step)
        Z = lit(net, s["Z"])
        if self.profond:
            D = lit(net, s["D"])
            s["z"] = Z[0] + D[0], Z[1] + D[1]
        else:
            s["z"] = Z[0], Z[1]
        r2 = s["z"][0] * s["z"][0] + s["z"][1] * s["z"][1]
        s["dehors"] = r2.op("GREATER_THAN", LOIN ** 2 - .01)
        if self.lent:
            s["part"] = n(0)
            s["tours"] = s["E"] if "E" in s else Z[2]
        else:
            p = self.degre if isinstance(self.degre, N) else n(self.degre)
            s["part"] = (1 - log(log(r2.least(1.01)) / (2 * math.log(LOIN))) / log(p)).least(0).most(1)      # la fraction du dernier tour : plus de marches entre les bandes
            s["tours"] = Z[2] + s["part"]
        return s

    # ---- ce qu'on note en route
    def retient(self, tout):
        net, out = self.net, {}
        if self.lent:
            out["E"] = ("FLOAT", 0.0)
        if tout:
            out["T"] = ("VECTOR", pose(net, 1e3, 0, 0))     # le plus près du centre ; puis ce que demande la couleur
            if self.couleurs == SOIE:
                out["S"] = ("VECTOR", pose(net, 0, 0, 0))
            if self.couleurs == PHOTO:
                out["I"] = ("VECTOR", pose(net, 0, 0, 0))
        return out

    def note(self, s, z, z2, rang, go):
        net, out = self.net, {}
        r2 = z2[0] * z2[0] + z2[1] * z2[1]
        if "E" in s:
            pas = (z2[0] - z[0]) * (z2[0] - z[0]) + (z2[1] - z[1]) * (z2[1] - z[1])
            out["E"] = s["E"] + exp(-(r2.root()) - (.02 / pas.least(1e-6) if self.formule == AIMANT else 0)) * go
        loin = (1 - go) * 1e3
        if "T" in s:
            t = lit(net, s["T"])
            k = t[1]
            if self.couleurs in (CROIX, ANNEAUX, PERLES):
                d = {CROIX: lambda: abs(z2[0]).most(abs(z2[1])), ANNEAUX: lambda: abs(r2.root() - .6), PERLES: lambda: dist(z2[0] - .35, z2[1] - .35)}[self.couleurs]()
                best = d + loin
                k = k.least(exp(-best * (4 if self.couleurs == PERLES else 7)))
            out["T"] = pose(net, t[0].most(r2.root() + loin), k, 0)
        if "S" in s:
            q = lit(net, s["S"])
            a = (angle(z2) * 4).sin() * .5 + .5
            out["S"] = pose(net, q[0] + a * go, q[1] + (q[0] - q[1]) * go, 0)      # la somme, et la somme d'avant
        if "I" in s:
            q = lit(net, s["I"])
            hit = abs(z2[0]).least(abs(z2[1])).under(.5) * (1 - q[2]) * go * rang.over(.5)
            out["I"] = net("ShaderNodeMix", {0: hit.v, 4: s["I"], 5: pose(net, *z2, 1)}, data_type="VECTOR").outputs[1]
        return out

    def hauteur(self, s):
        """De quoi placer la couleur : serré près du bord, large au loin"""
        return s["tours"].least(0).root() * .42

    def teinte(self, s):
        """→ la couleur hors de l'ensemble"""
        F, h = self.F, self.hauteur(s)
        if self.couleurs == SOIE:
            q, n = lit(self.net, s["S"]), lit(self.net, s["Z"])[2]
            a, b = q[0] / n.least(1), q[1] / (n - 1).least(1)
            return F.palette((b + (a - b) * s["part"]) * 1.5 + h * .25)
        if self.couleurs in (CROIX, ANNEAUX, PERLES):
            k = lit(self.net, s["T"])[1]
            return times(self.net, F.palette(k * .6 + h * .2), .25 + k * .95)
        c = F.palette(h)
        if self.couleurs == PHOTO:                      # le calque lui-même, pris dans la fractale
            q = lit(self.net, s["I"])
            w, high = F.L.w or 600, F.L.h or 600
            ic, ia = F.L.at(q[0] * w, q[1] * high, "EXTEND") if not F.L.forme else (F.L.src, F.n(1))
            c = self.net.mix((q[2] * ia).v, c, ic)
        return c


def carre_ecart(d, z):
    """(z + d)² - z², sans jamais soustraire deux grands nombres"""
    return fois(d, (z[0] * 2 + d[0], z[1] * 2 + d[1]))


def fractale(F):
    net, v = F.net, F.v
    E = Ensemble(F)
    s = E.voyage(*F.place())
    c = F.eclaire(lambda x, y: E.hauteur(E.voyage(x, y, False)), E.hauteur(s), E.teinte(s), lambda h, g: .25 / (h.least(.05) * g))
    near = lit(net, s["T"])[0]
    dedans = net.mix((v("motif") * .01).most(1).v, F.col("dedans"), times(net, F.palette(near * 1.2), (near * 1.6).most(1) * v("motif") * .01))
    return F.sortie(net.mix(s["dehors"].v, dedans, c), 1 - (1 - s["dehors"]) * v("trou") * .01)


# ---------------------------------------------------------------- Newton : vers quelle racine glisse-t-on, et en combien de pas ?
def newton(F):
    net, v = F.net, F.v
    n, px, pas = v("degre").least(1.5), F.echelle(), v("pas") * .01

    def voyage(x, y):
        def step(_rang, s):
            Z = lit(net, s["Z"])
            z = Z[0], Z[1]
            w = puissance(z, n - 1)
            f = fois(z, w)
            e = divise((f[0] - 1, f[1]), (w[0] * n, w[1] * n))
            e = e[0] * pas - v("nx") * .1, e[1] * pas - v("ny") * .1
            d = dist(*e)
            return {"Z": pose(net, z[0] - e[0], z[1] - e[1], Z[2] + exp(-.06 / d.least(1e-4)))}
        return lit(net, tours(net, F.finesse, {"Z": ("VECTOR", pose(net, v("re") + x * px, v("im") + y * px))}, step)["Z"])
    Z = voyage(*F.place())
    racine = (angle(Z) / TAU * n).round() / n
    shade = exp(-(Z[2] - 1).least(0) * v("ombre") * .0028)
    c = times(net, F.palette(racine + Z[2] * .012), shade)
    c = F.eclaire(lambda x, y: voyage(x, y)[2] * .12, Z[2] * .12, c, lambda _h, g: .45 / g)
    return F.sortie(c)


# ---------------------------------------------------------------- Lyapounov : une population qui change de règle à chaque saison se calme, ou devient folle
def lyapunov(F):
    net, v = F.net, F.v
    suite, px = SUITES[F.opt["suite"]], F.echelle(300)
    rep = max(1, round(F.finesse / len(suite)))

    def voyage(x, y):
        a, b = (v("re") + x * px).least(0).most(4), (v("im") - y * px).least(0).most(4)

        def step(rang, s):
            q = lit(net, s["X"])
            p, k = q[0], q[1]
            vu = rang.over(rep * .12)                   # les premières saisons ne comptent pas
            for lettre in suite:
                r = a if lettre == "A" else b
                k = k + log(abs(r * (1 - p * 2)).least(1e-6)) * vu
                p = (r * p * (1 - p)).least(1e-7).most(1)
            return {"X": pose(net, p, k)}
        return lit(net, tours(net, rep, {"X": ("VECTOR", pose(net, (v("depart") * .01).least(.01).most(.99), 0))}, step)["X"])[1] / (rep * len(suite) * .88)
    k = voyage(*F.place())
    x, y = F.place()
    a, b = v("re") + x * px, v("im") - y * px
    permis = a.over(0) * b.over(0) * a.under(4) * b.under(4)         # au-delà, la population n'existe plus
    calme, h = k.under(0) * permis, lambda k: (-k).least(0).root()
    c = times(net, F.palette(h(k) * .9), (h(k) * 2.2).most(1))
    c = F.eclaire(lambda x, y: h(voyage(x, y)) * 2, h(k) * 2, c, lambda h, g: h / (g * 2))
    fou = times(net, F.col("chaos"), 1 + exp(-k.least(0) * 5) * 2 * permis)
    return F.sortie(net.mix(calme.v, fou, c), 1 - (1 - calme) * v("trou") * .01)


range_("fractale", fractale)
range_("newton", newton)
range_("lyapunov", lyapunov)
