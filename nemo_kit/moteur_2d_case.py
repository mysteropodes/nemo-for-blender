"""La planche des images du moteur 2D, telle que la carte la remplit (guillotiere 0.7 et vello_encoding 0.9, mêmes choix pas à pas) : ce qui n'y trouve pas de place ne se dessine pas, sans un mot.
La refaire ici, en nombres seulement, dit avant le dessin si une image va manquer."""
import random

LIBRE, PRISE, BOITE, RIEN = range(4)
PLEIN = .15                                             # mesuré sur 8 000 dessins tirés au sort : aucune image manquante ; à un quart, une
COTE = 8192                                             # la planche commence à 1024 de côté, double quand il le faut, et s'arrête là


# Un grand carré coupé en rectangles. nœud : [parent, suivant, précédent, état, couché ?, x0, y0, x1, y1]
class Cases:
    def __init__(self, cote):
        self.cote, self.N, self.vieux = cote, [[-1, -1, -1, LIBRE, False, 0, 0, cote, cote]], -1
        self.libres = [[], [], [0]]

    @staticmethod
    def _sorte(w, h):
        return 2 if w >= 256 or h >= 256 else 1 if w >= 32 or h >= 32 else 0

    def _cherche(self, w, h):
        sorte = self._sorte(w, h)
        for L in self.libres[sorte:]:
            mieux, choix, i = 0 if sorte == 2 else 1 << 31, -1, 0
            while i < len(L):
                q = self.N[L[i]]
                if q[3] != LIBRE:
                    L[i] = L[-1]
                    L.pop()
                    continue
                x, y = q[7] - q[5] - w, q[8] - q[6] - h
                if x >= 0 and y >= 0:
                    if x == 0 or y == 0:
                        choix = i
                        break
                    n = min(x, y)
                    if n > mieux if sorte == 2 else n < mieux:
                        mieux, choix = n, i
                i += 1
            if choix >= 0:
                k, L[choix] = L[choix], L[-1]
                L.pop()
                return k
        return -1

    def _neuf(self, *q):
        k = self.vieux
        if k >= 0:
            self.vieux = self.N[k][1]
            self.N[k] = list(q)
            return k
        self.N.append(list(q))
        return len(self.N) - 1

    def prend(self, w, h):
        """→ le nœud de la place trouvée, ou -1"""
        k = self._cherche(w, h)
        if k < 0:
            return k
        q = self.N[k]
        _p, suivant, _a, _e, couche, x0, y0, x1, y1 = q
        if (x1 - x0, y1 - y0) == (w, h):
            q[3] = PRISE
            return k
        ou, droite = (x0, y0, x0 + w, y0 + h), (x1 - x0 - w) * h > w * (y1 - y0 - h)
        bout, reste = ((x0 + w, y0, x1, y1), (x0, y0 + h, x0 + w, y1)) if droite else ((x0, y0 + h, x1, y1), (x0 + w, y0, x1, y0 + h))
        plein = reste[2] > reste[0] and reste[3] > reste[1]
        if droite == couche:
            j = self._neuf(q[0], suivant, k, LIBRE, couche, *bout)
            q[1] = j
            if suivant >= 0:
                self.N[suivant][2] = j
            if not plein:
                q[3], q[5:] = PRISE, ou
                a, r = k, -1
            else:
                q[3] = BOITE
                a = self._neuf(k, -1, -1, PRISE, not couche, *ou)
                r = self._neuf(k, -1, a, LIBRE, not couche, *reste)
                self.N[a][1] = r
        else:
            q[3] = BOITE
            j = self._neuf(k, -1, -1, LIBRE, not couche, *bout)
            if plein:
                c = self._neuf(k, j, -1, BOITE, not couche, 0, 0, 0, 0)
                a = self._neuf(c, -1, -1, PRISE, couche, *ou)
                r = self._neuf(c, -1, a, LIBRE, couche, *reste)
                self.N[j][2], self.N[a][1] = c, r
            else:
                a, r = self._neuf(k, j, -1, PRISE, not couche, *ou), -1
                self.N[j][2] = a
        for i in (j, r):
            if i >= 0:
                self._range(i)
        return a

    def _range(self, k):
        q = self.N[k]
        self.libres[self._sorte(q[7] - q[5], q[8] - q[6])].append(k)

    def _jette(self, k):
        self.N[k][3], self.N[k][1], self.vieux = RIEN, self.vieux, k

    def _unit(self, k, j):
        """j, qui suit k, s'y ajoute"""
        q, s = self.N[k], self.N[j]
        if q[4]:
            q[7] += s[7] - s[5]
        else:
            q[8] += s[8] - s[6]
        q[1] = s[1]
        if q[1] >= 0:
            self.N[q[1]][2] = k
        self._jette(j)

    def rend(self, k):
        N = self.N
        N[k][3] = LIBRE
        while True:
            suivant, avant = N[k][1], N[k][2]
            if suivant >= 0 and N[suivant][3] == LIBRE:
                self._unit(k, suivant)
            if avant >= 0 and N[avant][3] == LIBRE:
                self._unit(avant, k)
                k = avant
            q = N[k]
            if q[2] >= 0 or q[1] >= 0 or q[0] < 0:
                return self._range(k)
            p = q[0]
            N[p][5:], N[p][3] = q[5:], LIBRE
            self._jette(k)
            k = p


# Les images présentes, et depuis quel dessin chacune n'a plus servi. sens : dans quel ordre les vieilles s'en vont, 1, -1 ou un tirage ; la carte, elle, le tire au sort
class Case:
    def __init__(self, sens=1):
        self.cases, self.la, self.tour, self.sens = Cases(1024), {}, 0, sens
        self.hasard = False                             # des vieilles sont parties entre d'autres qui restent : la carte a pu choisir autrement
        # la : {image: [largeur, hauteur, nœud, dernier dessin]}

    def copie(self, sens=None):
        q = Case(sens or self.sens)
        q.tour, q.la, c = self.tour, {k: list(v) for k, v in self.la.items()}, Cases(self.cases.cote)
        c.N, c.libres, c.vieux = [list(n) for n in self.cases.N], [list(n) for n in self.cases.libres], self.cases.vieux
        q.cases = c
        return q

    def _agrandit(self):
        cote = self.cases.cote * 2
        while cote <= COTE:
            c, la = Cases(cote), {}
            for k in sorted(self.la):
                w, h, _n, t = self.la[k]
                n = c.prend(w, h)
                if n < 0:
                    break
                la[k] = [w, h, n, t]
            else:
                self.cases, self.la = c, la
                return True
            cote *= 2
        return False

    def _vieilles(self):
        L = sorted((k for k, q in self.la.items() if q[3] < self.tour - 2), reverse=self.sens < 0)
        if abs(self.sens) > 1:
            random.Random(self.sens * 7919 + self.tour).shuffle(L)
        for k in L:
            self.cases.rend(self.la.pop(k)[2])
        self.hasard |= len(L) > 1 and bool(self.la)
        return bool(L)

    def serree(self):
        """Ne peut plus grandir, et pleine à PLEIN ou plus : là, l'ordre tiré au sort peut décider si une image entre"""
        return self.cases.cote == COTE and sum(q[0] * q[1] for q in self.la.values()) > PLEIN * COTE * COTE

    def dessine(self, images):
        """images : [(numéro, largeur, hauteur)], dans l'ordre du dessin → tout y est-il ?"""
        if not images:
            return True
        self.tour += 1
        rangee = tout = False
        while not tout:
            manque, tout = False, True
            for q in self.la.values():
                q[3] = min(q[3], self.tour - 1)
            for k, w, h in images:
                while k not in self.la:
                    n = self.cases.prend(w, h)
                    if n >= 0:
                        self.la[k] = [w, h, n, self.tour]
                    elif not rangee and self.tour >= 2 and max(w, h) <= self.cases.cote and self._vieilles():
                        rangee = True
                    else:
                        tout = not self._agrandit()
                        manque |= tout
                        break
                else:
                    self.la[k][3] = self.tour
                if not tout:
                    break
        return not manque
