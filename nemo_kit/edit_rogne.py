"""Les retouches fines d'un montage : rogner en refermant le trou, déplacer une coupe, faire glisser le contenu d'un plan, le faire coulisser entre ses voisins, changer sa vitesse, extraire un passage.
Pendant le geste, seuls les plans touchés changent pour de vrai ; ceux qui suivent ne bougent qu'à l'écran, et vraiment à la fin."""
import math
from . import edit_clips as ec, edit_fondu, remap, sound
from .reperes import T

# mode → ce que la souris fait par image de décalage : (début, fin, contenu) du plan
SUITE, COUPE, DEDANS, ENTRE, VITESSE = "suite", "coupe", "dedans", "entre", "vitesse"


def glisse_dedans(c):
    """La vidéo ou le son qui peut défiler dans ce plan, ou None"""
    s = remap.film(c.k) if c.k and c.genre in {"MOVIE", "SOUND"} else None
    return s if s is not None and "ak_start" in s and "ak_remap" not in s else None


def voisins(m, c):
    """(plan qui touche celui-ci à gauche, à droite), sur sa piste"""
    V = [q for q in m.clips if q is not c and q.k and q.son == c.son and q.piste == c.piste]
    return next((q for q in V if q.b == c.a - 1), None), next((q for q in V if q.a == c.b + 1), None)


def libre(m, c):
    """(première, dernière) image avant de toucher un autre plan de la piste"""
    V = [q for q in m.clips if q is not c and q.son == c.son and q.piste == c.piste]
    return max([m.debut, *(q.b + 1 for q in V if q.b < c.a)]), min([10 ** 6, *(q.a - 1 for q in V if q.a > c.b)])


def suivants(scene, m, pivot, d, sauf=()):
    """Les plans qui commencent après l'image pivot, avec leur décalage : [(nom, début, fin, décalage)]. Une piste verrouillée ne bouge pas, et rien ne vient mordre sur un plan resté en place"""
    out, V = [], ec.verrous(scene)
    for son, piste in {(c.son, c.piste) for c in m.clips}:
        if ec.nom_piste(son, piste) in V:
            continue
        L = [c for c in m.clips if c.son == son and c.piste == piste and c.k and c.k.name not in sauf]
        S = [c for c in L if c.a > pivot]
        if S:
            reste = max((c.b for c in m.clips if c.son == son and c.piste == piste and c.a <= pivot and c.k and c.k.name not in sauf), default=m.debut - 1)
            e = max(d, reste + 1 - min(c.a for c in S)) if d < 0 else d
            out += [(c.k.name, c.a, c.b, e) for c in S]
    return out


def decale(scene, pivot, d, sauf=()):
    """Déplace pour de vrai tout ce qui suit cette image"""
    ec.sale(scene)
    m = ec.lis(scene)
    for n, a, _b, e in suivants(scene, m, pivot, d, sauf):
        if e:
            c = m.clip(n)
            ec.glisse(scene, c, a + e, c.piste)
    ec.sale(scene)


class Rogne:
    """Une retouche en cours. va(d) la montre à d images du départ ; fin() la garde ; renonce() remet tout"""

    def __init__(self, context, scene, cle, mode, bord=1):
        self.context, self.scene, self.cle, self.mode, self.bord, self.d = context, scene, cle, mode, bord, 0
        edit_fondu.denoue(scene)
        m = ec.lis(scene)
        c = m.clip(cle)
        g, dr = voisins(m, c)
        self.son, self.pivot = c.son, c.b
        self.pour = {cle: (0, 0, 0)}                    # nom → (début, fin, contenu) par image de décalage
        if mode == SUITE:
            self.pour[cle] = (0, 1, 0) if bord > 0 else (0, -1, -1)
        elif mode == COUPE:
            x, y = (c, dr) if bord > 0 else (g, c)
            self.pour = {q.k.name: k for q, k in ((x, (0, 1, 0)), (y, (1, 0, 0))) if q}
        elif mode == DEDANS:
            self.pour[cle] = 0, 0, 1
        elif mode == ENTRE:
            self.pour = {cle: (1, 1, 1), **({g.k.name: (0, 1, 0)} if g else {}), **({dr.k.name: (1, 0, 0)} if dr else {})}
        self.la = {n: [q.a, q.b, 0] for n in self.pour for q in [m.clip(n)]}
        self.de = {n: (q[0], q[1]) for n, q in self.la.items()}
        self.lim = self._limites(m, c, g, dr)
        self.apres = suivants(scene, m, self.pivot, 1, (cle,)) if mode == SUITE else []

    def _limites(self, m, c, g, dr):
        """Le plus loin qu'on peut aller dans chaque sens"""
        lo, hi, L = -10 ** 6, 10 ** 6, []
        if self.mode == VITESSE:
            n = c.b - c.a + 1
            q = libre(m, c)
            place = q[1] - c.b if self.bord > 0 else c.a - q[0]
            lo, hi = math.ceil(n / 20) - n, min(n * 19, place)
            return (lo, hi) if self.bord > 0 else (-hi, -lo)
        for n, (ka, kb, kz) in self.pour.items():
            q = m.clip(n)
            za, zb = ec.media(self.scene, m, q)
            L += [(q.b - q.a, kb - ka), (q.a - za, ka - kz), (zb - q.b, kz - kb)]
        if self.mode in {COUPE, ENTRE}:                 # un bord sans voisin : le vide s'arrête au plan suivant
            A, B = libre(m, c)
            if self.mode == ENTRE or self.bord < 0:
                L += [] if g else [(c.a - A, 1)]
            if self.mode == ENTRE or self.bord > 0:
                L += [] if dr else [(B - c.b, -1)]
        for s, k in L:
            s = max(0, s)
            if k > 0:
                lo = max(lo, -(s // k))
            elif k < 0:
                hi = min(hi, s // -k)
        return min(0, lo), max(0, hi)

    def _met(self, n, a, b, z):
        """Ce plan va de a à b, son contenu décalé de z depuis le départ"""
        m, la = ec.lis(self.scene), self.la[n]
        c = m.clip(n)
        k, dz = ec.porteur(self.scene, c), z - la[2]
        if [a, b, z] == la:
            return
        T().give_span(k, self.scene)
        if dz and self.mode == DEDANS:                  # les clés restent où elles sont : seule l'image défile
            s = glisse_dedans(c)
            remap.place(s, s["ak_start"] + dz)
        elif dz:
            T().move_span(k, dz, True)
        T().set_span(k, a, b)
        la[:] = a, b, z
        self.montre(m, c, a, b)

    @staticmethod
    def montre(m, c, a, b):
        """Ce plan se dessine entre ces images"""
        c.a, c.b, c.s, c.d = a, b, m.temps(a), (b - a + 1) / m.ips
        m.duree = max(q.s + q.d for q in m.clips)

    def va(self, d):
        d = self.d = max(self.lim[0], min(self.lim[1], int(d)))
        if self.mode == VITESSE:
            m, (a, b) = ec.lis(self.scene), self.de[self.cle]
            self.montre(m, m.clip(self.cle), *((a, b + d) if self.bord > 0 else (a + d, b)))
            return d
        for n, (ka, kb, kz) in self.pour.items():
            a, b = self.de[n]
            self._met(n, a + ka * d, b + kb * d, kz * d)
        m = ec.lis(self.scene)
        for n, a, b, _e in self.apres:
            c = m.clip(n)
            c.z = self.pousse()
            self.montre(m, c, a + c.z, b + c.z)
        T().refresh_visibility(self.scene)
        return d

    def pousse(self):
        """De combien avance ce qui suit"""
        return (self.d if self.bord > 0 else -self.d) if self.mode == SUITE else 0

    def image(self):
        """L'image à regarder pendant le geste : celle du bord qui bouge"""
        a, b, _z = self.la[self.cle]
        if self.mode == DEDANS or self.mode == VITESSE:
            return None
        if self.mode == ENTRE or self.bord < 0:
            return a
        return b

    def fin(self):
        """Garde la retouche"""
        s, d = self.scene, self.d
        if self.mode == VITESSE and d:
            self._vitesse(d)
        ec.sale(s)
        if self.mode == SUITE and d:
            decale(s, self.pivot, self.pousse(), (self.cle,))
        noue(self.context, s)

    def _vitesse(self, d):
        s, (a, b) = self.scene, self.de[self.cle]
        ec.sale(s)
        k, n = ec.lis(s).clip(self.cle).k, b - a + 1
        long = n + (d if self.bord > 0 else -d)
        etire(self.context, s, k, long)
        if self.bord < 0:
            T().move_span(k, b - (a + long - 1), True)

    def renonce(self):
        self.va(0)
        ec.sale(self.scene)
        noue(self.context, self.scene)


def noue(context, scene):
    """Les transitions reviennent, et l'ordre des calques suit les pistes"""
    ec.accorde(scene)
    edit_fondu.renoue(context, scene)
    ec.accorde(scene)


def etire(context, scene, k, long):
    """Le plan dure long images, et joue plus vite ou plus lentement"""
    a, b = T().span_of(k, scene)
    T().give_span(k, scene)
    remap.stretch(context, [k], long / (b - a + 1))
    T().set_span(k, a, a + long - 1)
    sound.hushed(scene, {k})


# ---------------------------------------------------------------- d'un seul coup
def bout(context, scene, cle, f, bord):
    """Rogne le plan à la tête de lecture et referme le trou. bord −1 : retire ce qui est avant l'image f ; 1 : ce qui commence là → la nouvelle place de la tête, ou None"""
    r = Rogne(context, scene, cle, SUITE, bord)
    a, b = r.de[cle]
    if not a < f <= b:
        r.renonce()
        return None
    r.va(f - a if bord < 0 else f - 1 - b)
    r.fin()
    return a if bord < 0 else f


def pistes(scene, m):
    """Les pistes qu'on peut toucher : [(son, numéro)]"""
    V = ec.verrous(scene)
    return [q for q in {(c.son, c.piste) for c in m.clips} if ec.nom_piste(*q) not in V]


def extrait(context, scene, a, b, referme):
    """Retire tout ce qui est entre ces deux images, sur les pistes libres ; referme : la suite vient boucher le trou"""
    with edit_fondu.geste(context, scene):
        for son, piste in pistes(scene, ec.lis(scene)):
            ec.fait_place(context, scene, son, piste, a, b, ())
        if referme:
            decale(scene, b, a - b - 1)


def trou(m, son, piste, f):
    """(première, dernière) image du vide qui contient f sur cette piste, ou None s'il n'y a rien après"""
    L = [c for c in m.clips if c.son == son and c.piste == piste]
    if any(c.a <= f <= c.b for c in L) or not any(c.a > f for c in L):
        return None
    return max([m.debut, *(c.b + 1 for c in L if c.b < f)]), min(c.a for c in L if c.a > f) - 1


def referme(context, scene, son, piste, f=None):
    """Referme le vide à l'image f, ou tous ceux de la piste → combien"""
    n, bloque = 0, ec.lis(scene).debut
    with edit_fondu.geste(context, scene):
        while True:
            m = ec.lis(scene)
            L = sorted((c for c in m.clips if c.son == son and c.piste == piste and c.a >= bloque), key=lambda c: c.a)
            fins = [bloque, *(c.b + 1 for c in L)]
            q = trou(m, son, piste, f) if f is not None else next(((v, c.a - 1) for v, c in zip(fins, L) if c.a > v), None)
            if q is None or n and f is not None:
                return n
            decale(scene, q[0], q[0] - q[1] - 1)
            n, bloque = n + 1, next((c.a for c in sorted(ec.lis(scene).clips, key=lambda c: c.a) if c.son == son and c.piste == piste and c.a >= q[0]), q[1] + 1)


def groupe(context, scene, cles, d, dv=0, da=0, double=None):
    """Déplace plusieurs plans ensemble de d images, et de quelques pistes : dv pour l'image, da pour le son. Ce qui est dessous est rogné. double(objet) → sa copie : ce sont alors des copies qui partent
    → le nom des plans arrivés"""
    with edit_fondu.geste(context, scene):
        m = ec.lis(scene)
        L = [m.clip(n) for n in cles]
        d = max(d, m.debut - min(c.a for c in L))
        va = [(c.k, c.son, c.a + d, c.b + d, max(1, c.piste + (da if c.son else dv))) for c in L]
        if double:
            va = [(double(k), *q) for k, *q in va]
            for k, *_q in va:
                k[ec.APERCU] = 1                        # le temps de faire la place, les copies ne comptent pas comme des plans
                k.pop(ec.PASSAGE, None)
            ec.sale(scene)
        for _k, son, a, b, p in va:
            ec.fait_place(context, scene, son, p, a, b, [q[0] for q in va])
        for k, _son, a, _b, p in va:
            k.pop(ec.APERCU, None)
            ec.sale(scene)
            ec.glisse(scene, ec.lis(scene).clip(k.name), a, p)
            ec.sale(scene)
        return [q[0].name for q in va]


def vitesse(context, scene, cle, pour_cent, suite=True):
    """Donne cette vitesse au plan, en pour cent de la vraie. suite : ce qui vient après s'écarte ou se rapproche ; sinon le plan s'arrête au suivant"""
    with edit_fondu.geste(context, scene):
        m = ec.lis(scene)
        c = m.clip(cle)
        a, b, n = c.a, c.b, c.b - c.a + 1
        long = max(1, round(n * allure(c) / pour_cent))
        fin = libre(m, c)[1]
        etire(context, scene, ec.porteur(scene, c), long)
        ec.sale(scene)
        if suite:
            decale(scene, b, long - n, (cle,))
        elif a + long - 1 > fin:
            ec.borne(scene, ec.lis(scene).clip(cle), a, fin)


def allure(c):
    """La vitesse de ce plan, en pour cent de la vraie"""
    s = glisse_dedans(c)
    v = float(s.get("ak_stretch", 100)) if s is not None else float(c.k.get("ak_etire", 100)) if c.k else 100.0
    return 10000 / max(.01, v)


def fige(context, scene, cle, f):
    """Coupe le plan à cette image et arrête la suite dessus → le nom du morceau figé, ou None"""
    c = ec.lis(scene).clip(cle)
    if c is None or glisse_dedans(c) is None or c.genre != "MOVIE" or not c.a <= f <= c.b:
        return None
    with edit_fondu.geste(context, scene):
        c = ec.lis(scene).clip(cle)
        n = ec.scinde(context, scene, c, f) if f > c.a else c
        s = remap.film(n.k)
        remap.on(s, scene, [(f, remap.now(s, scene, f))])
        sound.hushed(scene, {n.k, s})
    return n.k.name


def recolle(context, scene, cle):
    """Annule une coupe : le plan reprend le morceau qui le suit, s'il vient du même média au même moment → vrai si c'est fait"""
    m = ec.lis(scene)
    c = m.clip(cle)
    q = voisins(m, c)[1] if c else None
    s, t = (glisse_dedans(x) if x else None for x in (c, q))
    if s is None or t is None or c.de != q.de or round(s["ak_start"]) != round(t["ak_start"]) or s.get("ak_stretch", 100) != t.get("ak_stretch", 100):
        return False
    with edit_fondu.geste(context, scene):
        m = ec.lis(scene)
        c, q = m.clip(cle), m.clip(q.k.name)
        fin = q.b
        ec.ote(context, scene, [q])
        ec.borne(scene, ec.lis(scene).clip(cle), c.a, fin)
    return True
