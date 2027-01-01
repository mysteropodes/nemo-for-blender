"""Où tombe chaque chose à l'écran dans le mode Edit, dans le plan comme en grand : une seule mesure pour les deux, et le glissement de l'un à l'autre.
Que du calcul, en points d'interface, y vers le bas."""
import math
from .edit_plan import BORD, PISTE_A, PISTE_V, PPS, REGLE, ROUGE

GOUTTIERE, REGLE_G, MINI, MAXI = 128, 26, .12, 8        # en grand : la colonne des pistes, la règle ; l'échelle du plan
NOM = 22                                                # la hauteur du nom posé sur un montage, et son écart


def mix(a, b, e):
    return a + (b - a) * e


def borne(v, a, b):
    return max(a, min(b, v))


def doux(t):
    t = borne(t, 0, 1)
    return t * t * (3 - 2 * t)


def dedans(r, x, y, m=0):
    return r[0] - m <= x <= r[0] + r[2] + m and r[1] - m <= y <= r[1] + r[3] + m


class Vue:
    """Le regard : le coin du plan, son échelle, et le montage ouvert en grand (« ouvert », et « e » de 0 dans le plan à 1 en grand)"""

    def __init__(self):
        self.x, self.y, self.k, self.W, self.H = 0.0, 0.0, .6, 1.0, 1.0
        self.ouvert, self.e, self.t0, self.pps, self.sy = None, 0.0, 0.0, 40.0, 0.0
        self.avant, self.vise = None, None              # le regard d'avant l'ouverture ; où va l'animation en cours

    def ecran(self, r):
        return (r[0] - self.x) * self.k, (r[1] - self.y) * self.k, r[2] * self.k, r[3] * self.k

    def zone(self, p, z, vus=None):
        """Une zone à l'écran, pour poser son nom : vue de loin, il monte au-dessus des noms des montages qu'elle contient"""
        vus = {} if vus is None else vus                # chacune une seule fois, même quand elles s'emboîtent toutes
        if z["id"] in vus:
            return vus[z["id"]]
        r = self.ecran(p.rect(z))
        haut = [(self.zone(p, o, vus) if o["id"][0] == "z" else self.ecran(p.rect(o)))[1] - NOM for o in p.contenu(z) if o["id"][0] in "ez"]
        y = min([r[1], *haut])
        vus[z["id"]] = r[0], y, r[2], r[3] + r[1] - y
        return vus[z["id"]]

    def zones(self, p):
        """{numéro: sa place}. Celles de dedans d'abord : chacune ne se mesure qu'une fois"""
        vus = {}
        for z in sorted(p.d["zones"], key=lambda z: z["w"] * z["h"]):
            self.zone(p, z, vus)
        return vus

    def plan(self, x, y):
        return x / self.k + self.x, y / self.k + self.y

    def cadre(self, r, m=.86, haut=2.0):
        """(x, y, k) qui montre ce rectangle entier"""
        k = borne(min(self.W * m / max(r[2], 1), (self.H - 40) * m / (r[3] + 30), haut), MINI, MAXI)
        return r[0] + r[2] / 2 - self.W / 2 / k, r[1] + r[3] / 2 - (self.H / 2 + 10) / k, k

    # ------------------------------------------------------------ l'animation du regard
    def va(self, x, y, k, e, t, fin=None):
        """Part vers ce regard. t : l'heure"""
        self.vise = {"de": (self.x, self.y, self.k, self.e), "a": (x, y, k, e), "t": t, "fin": fin}

    def avance(self, t, duree=.32):
        """Un pas de l'animation → vrai tant qu'elle dure"""
        v = self.vise
        if v is None:
            return False
        p = doux((t - v["t"]) / duree)
        (x0, y0, k0, e0), (x1, y1, k1, e1) = v["de"], v["a"]
        self.k = k0 * (k1 / k0) ** p
        s = p if abs(k1 - k0) < 1e-6 else (1 / self.k - 1 / k0) / (1 / k1 - 1 / k0)       # le point visé va tout droit
        self.x, self.y, self.e = mix(x0, x1, s), mix(y0, y1, s), mix(e0, e1, p)
        if p < 1:
            return True
        self.vise = None
        if v["fin"]:
            v["fin"]()
        return False


class Place:
    """Un montage à l'écran : son cadre, ses pistes, et l'endroit de chaque image. r : son rectangle dans le plan ; pistes : « v » ou « a », de haut en bas"""

    def __init__(self, vue, r, pistes, en_grand):
        k, e = vue.k, vue.e if en_grand else 0.0
        x, y, w, h = vue.ecran(r)
        self.k, self.e, self.pistes = k, e, pistes
        Y, A, q = [], [], REGLE * k
        for i, p in enumerate(pistes):
            if p == "a" and i and pistes[i - 1] == "v":
                q += ROUGE * k
            t = (PISTE_V if p == "v" else PISTE_A) * k
            Y.append(q + 3 * k)
            A.append(t)
            q += t + 3 * k
        self.g, self.pps, self.t0, self.regle = BORD * k, PPS * k, 0.0, REGLE * k
        self.bas = q
        if e:
            v, a = pistes.count("v"), pistes.count("a")
            f, q = borne((vue.H - REGLE_G - 40) / (v * 62 + a * 46 + 20), .62, 1.5), REGLE_G + 6 - vue.sy
            for i, p in enumerate(pistes):
                if p == "a" and i and pistes[i - 1] == "v":
                    q += 12
                t = (56 if p == "v" else 40) * f
                Y[i], A[i] = mix(Y[i], q, e), mix(A[i], t, e)
                q += t + 6
            x, y, w, h = mix(x, 0, e), mix(y, 0, e), mix(w, vue.W, e), mix(h, vue.H, e)
            self.g, self.pps, self.t0, self.regle, self.bas = mix(self.g, GOUTTIERE, e), mix(self.pps, vue.pps, e), vue.t0 * e, mix(self.regle, REGLE_G, e), q
        self.x, self.y, self.w, self.h, self.Y, self.A = x, y, w, h, Y, A

    @property
    def r(self):
        return self.x, self.y, self.w, self.h

    def X(self, t):
        """Où est cette seconde"""
        return self.x + self.g + (t - self.t0) * self.pps

    def t(self, x):
        """La seconde sous ce point"""
        return (x - self.x - self.g) / self.pps + self.t0

    def boite(self, c):
        """Le rectangle d'un plan"""
        return self.X(c.s), self.y + self.Y[c.rang], c.d * self.pps, self.A[c.rang]

    def rang(self, y, sorte):
        """La piste de cette sorte la plus proche de cette hauteur"""
        L = [i for i, p in enumerate(self.pistes) if p == sorte]
        return min(L, key=lambda i: abs(self.y + self.Y[i] + self.A[i] / 2 - y), default=None)


def port(r):
    """Le rond d'où l'on tire une flèche, au bord droit d'un montage"""
    return r[0] + r[2] + 12, r[1] + r[3] / 2


class Courbe:
    """Une flèche entre deux montages, vus à l'écran : elle part du bord le plus proche et contourne quand elle revient en arrière"""

    def __init__(self, a, b, k):
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        if bx + bw / 2 < ax + aw / 2:
            h = 60 * k + abs(ay - by) * .3
            p, q = (ax + aw * .6, ay - 24), (bx + bw * .6, by - 26)
            y = min(p[1], q[1]) - h
            u, v = (p[0], y), (q[0], y)
        else:
            p, q = (ax + aw + 2, ay + ah / 2), (bx - 3, by + bh / 2)
            if q[0] < p[0] + 10:                        # l'un sous l'autre
                p, q = (ax + aw / 2, ay + ah + 2), (bx + bw / 2, by - 26)
                if by < ay:
                    p, q = (p[0], ay - 26), (q[0], by + bh + 3)
                n = (q[1] - p[1]) / 2
                u, v = (p[0], p[1] + n), (q[0], q[1] - n)
            else:
                m = max(26 * k, (q[0] - p[0]) * .5)
                u, v = (p[0] + m, p[1]), (q[0] - m, q[1])
        self.p, self.u, self.v, self.q = p, u, v, q
        self.m = self.f(.5)

    def f(self, t):
        return tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d for a, b, c, d in zip(self.p, self.u, self.v, self.q))

    def points(self, n=24):
        return [self.f(i / n) for i in range(n + 1)]

    def pres(self, x, y, d):
        return any(math.hypot(x - a, y - b) < d for a, b in self.points())


def colle(P, s, d, marge, debut=True, fin=True):
    """Aimante un plan de d secondes posé en s sur la plus proche de ces coupes → (où, la coupe ou None)"""
    out, best, trait = s, marge, None
    for p in P:
        for ok, v in ((debut, s), (fin, s + d)):
            if ok and abs(v - p) < best:
                best, out, trait = abs(v - p), p - (v - s), p
    return max(0, out), trait if out >= 0 else None


def pas_de_regle(pps):
    """L'écart entre deux nombres de la règle, en secondes"""
    return next((p for p in (.2, .4, 1, 2, 5, 10, 30, 60, 120, 300) if p * pps > 52), 600)
