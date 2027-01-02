"""Ce que chaque dessin du moteur 2D demande à la planche des images (moteur_2d_case.py), et dans quel ordre les y ranger quand elles ne tiennent pas comme elles viennent.
Les numéros et les tailles sont ceux que le moteur se donne : peintures.rs, recettes.rs, photos.rs et halos.rs."""
import math
import numpy as np
from .moteur_2d_case import Case

PHOTO, HALOS = 5, (1, 2, 6)                             # les genres de calque qui ont leur image à eux : une photo adoucie ; un flou, une lueur, un bord doux
TIRAGES = 1, -1, 2, 3, 4, 5
COTE = 4096                                             # le plus grand côté d'un halo, et la largeur de l'image qui les porte tous
TRIS = (lambda w, h: w * h, lambda w, h: (max(w, h), min(w, h)), lambda w, h: (h, w), lambda w, h: (w, h))      # les plus grandes d'abord : selon ce qu'on appelle grande, l'une ou l'autre de ces rangées tient


def _moities(w, h):
    """La taille d'une image et de ses réductions"""
    L = [(w, h)]
    while max(L[-1]) > 16:
        w, h = L[-1]
        L.append(((w + 1) // 2, (h + 1) // 2))
    return L


class Planche:
    def __init__(self):
        self.vues = [Case()]                            # une seule tant que rien n'est tiré au sort ; ensuite TIRAGES façons de le faire, qui doivent toutes passer
        self.images = {}                                # {numéro: [ses tailles, de la pleine à la plus réduite ; sa matrice ; le rang de chacune]}
        self.photos, self.fondus = {}, {}               # {(numéro, emploi): (taille, rang)} ; {forme: la plus petite et la plus grande largeur de son bord}
        self.page, self.combien, self._rang = None, 0, 0        # l'image des halos : (taille, rang), et combien elle en a déjà porté
        self.point = None                               # le rang de l'image d'un seul point, qui fait de la place

    def _neuf(self, n=1):
        self._rang += n
        return self._rang - n

    def pose(self, numero, taille, matrice, reduit):
        """Une image envoyée"""
        L = _moities(*taille) if reduit else [taille]
        r = self._neuf(len(L))
        self.images[numero] = [L, np.array(matrice[:4], float), dict(enumerate(range(r, r + len(L))))]

    def calcule(self, numero, taille, matrice):
        """Une image que la carte calcule : elle garde sa place tant qu'elle garde sa taille"""
        q = self.images.get(numero)
        if q and q[0][0] == taille and len(q) == 4:
            q[1] = np.array(matrice[:4], float)
        else:
            self.images[numero] = [[tuple(max(1, t >> n) for t in taille) for n in range(max(taille).bit_length())], np.array(matrice[:4], float), {}, True]

    def copie(self, vers, de):
        """Une image calculée, adoucie dans une autre de même taille"""
        if de in self.images:
            self.calcule(vers, self.images[de][0][0], self.images[de][1])

    # ---------------------------------------------------------------- ce qu'un dessin demande
    def _halos(self, L, cadres):
        """La grande image des halos, rangés comme le fait le moteur → sa taille et son rang"""
        x = y = haut = 0
        faut = [64, 64]
        for f, m, r, g in zip(*(L[k].tolist() for k in ("forme", "matrice", "rayon", "genre"))):
            b = cadres.get(f, (0, 0, 0, 0))
            fin = 2 ** (math.ceil(math.log2(min(1e6, max(1e-6, math.hypot(m[0], m[1]), math.hypot(m[2], m[3])))) * 4) / 4)
            if g == 6:
                mince, large = self.fondus.get(f, (0, 0))
                plus, jeu = 12 / (2 * (r + .012) + mince), r + large + .012
            else:
                ecart, jeu = ((.447, 1.5), (.125, 1.2))[g - 1]
                plus, jeu = 4 / max(ecart * r, 1e-6), jeu * r
            w, h = float(b[2] - b[0]) + 2 * jeu, float(b[3] - b[1]) + 2 * jeu
            pas = max(1 / min(plus, fin), max(w, h) / (COTE - 8))
            w, h = math.ceil(w / pas) + 3, math.ceil(h / pas) + 3
            if x + w > COTE:
                x, y, haut = 0, y + haut, 0
            faut = [max(faut[0], x + w), max(faut[1], y + h)]
            x, haut = x + w, max(haut, h)
        t = self.page and self.page[0]
        if t is None or t[0] < faut[0] or t[1] < faut[1] or self.combien < len(L):
            t, self.combien = t or (0, 0), -(-len(L) // 32) * 32
            self.page = (min(COTE, max(-(-faut[0] // 256) * 256, t[0])), max(-(-faut[1] // 256) * 256, t[1])), self._neuf()
        return self.page

    def demande(self, calques, cadres):
        """→ [(rang, largeur, hauteur, le calque qui la montre)], dans l'ordre du dessin"""
        flous = np.isin(calques["genre"], HALOS)
        out, emplois, page = {}, {}, self._halos(calques[flous], cadres) if flous.any() else None
        I = np.flatnonzero(flous | (calques["peinture"] != 0) & ((calques["genre"] == 0) | (calques["genre"] == PHOTO)))
        L = calques[I]
        for i, n, g, a, rayon in zip(I.tolist(), *(L[k].tolist() for k in ("peinture", "genre", "matrice", "rayon"))):
            if g in HALOS:
                out.setdefault(page[1], (page[1], *page[0], None))
                continue
            if n not in self.images:                    # le moteur le dira lui-même
                continue
            T, p, rangs, *_calculee = self.images[n]
            fin = max(math.hypot(a[0] * x + a[2] * y, a[1] * x + a[3] * y) for x, y in (p[:2], p[2:]))      # points de l'écran par point de l'image : montrée petite, elle y entre réduite
            k = min(max(0, math.floor(math.log2(1 / max(fin, 1e-6)) + .5)), len(T) - 1)
            if g == PHOTO:
                e = emplois[n] = emplois.get(n, 0) + 1
                t = T[min(max(k, int(math.log2(max(rayon / 4, 1)))), len(T) - 1)]
                if self.photos.get((n, e), (None,))[0] != t:
                    self.photos[n, e] = t, self._neuf()
                q = self.photos[n, e][1]
                out.setdefault(q, (q, t[0] + 4, t[1] + 4, None))
                continue
            if k not in rangs:
                rangs[k] = self._neuf()
            out.setdefault(rangs[k], (rangs[k], *T[k], i))
        return list(out.values())

    # ---------------------------------------------------------------- avant un dessin
    def prepare(self, calques, cadres):
        """Ce dessin passe-t-il tel quel ? Alors il est noté → None. Sinon, une fois la planche vidée : les calques à dessiner d'abord, hors de la vue, pour qu'il passe. False : rien n'y fait"""
        D = self.demande(calques, cadres)
        L = [q[:3] for q in D]
        if all(q[0] in v.la for q in L for v in self.vues):
            return all([v.dessine(L) for v in self.vues]) and None
        V = [v.copie() for v in self.vues]
        bon = all([v.dessine(L) for v in V])
        if len(V) == 1 and (V[0].hasard or not bon):    # un tirage au sort : il faudra que tous passent
            self.vues = [self.vues[0].copie(n) for n in TIRAGES]
            V = [v.copie() for v in self.vues]
            bon = all([v.dessine(L) for v in V])
        if bon and not any(v.hasard and v.serree() for v in V):
            self.vues = V
            return None
        if self.point is None:
            self.point = self._neuf()
        for v in self.vues:
            for _ in range(3):
                v.dessine([(self.point, 1, 1)])
        for tri in TRIS:
            D_ = sorted((q for q in D if q[3] is not None), key=lambda q: tri(*q[1:3]), reverse=True)
            V = [v.copie() for v in self.vues]
            if all([v.dessine([q[:3] for q in D_]) and v.dessine(L) for v in V]):
                self.vues = V
                C = calques[[q[3] for q in D_]]
                C["mode"], C["opacite"] = 0, 1
                C["matrice"][:, 4:] += 1e5
                return C
        return False
