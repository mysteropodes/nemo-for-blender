"""Le fluide de l'effet Feu : l'air, la chaleur, la fumée et les braises, avancés pas à pas sur des grilles. Rien de Blender ici.
Unités : la hauteur de la compo vaut 1 ; x va vers la droite, y vers le bas. La grille dépasse par le haut, pour que la flamme sorte sans buter."""
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HAUT = .25                                              # ce que la grille dépasse en haut, en hauteurs de compo
TOURS = 24                                              # passes de la pression
BRAISES = 72
PASSAGES = 4                                            # moments du pas où l'on regarde si l'air traverse le feu
F = np.float32


def lisse(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hasard(x, y):
    """Un nombre de 0 à 1 par case entière, le même sur toutes les machines"""
    h = (x.astype(np.int64) * 374761393 + y.astype(np.int64) * 668265263) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF).astype(F) / F(16777216)


def _table():
    y, x = np.mgrid[0:256, 0:256]
    return hasard(x, y).ravel()


DES = _table()


def bruit(x, y):
    """Un hasard lissé, de 0 à 1 ; il se répète toutes les 256 cases"""
    i, j = np.floor(x), np.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    i, j = i.astype(np.int32) & 255, j.astype(np.int32) & 255
    i1, j0, j1 = (i + 1) & 255, j << 8, ((j + 1) & 255) << 8
    a, b, c, d = DES[j0 | i], DES[j0 | i1], DES[j1 | i], DES[j1 | i1]
    a = a + (b - a) * u
    return a + (c + (d - c) * u - a) * v


def lit(G, x, y):
    """Les grilles G lues entre leurs cases ; x et y en cases, le bord se prolonge"""
    h, w = G[0].shape
    x, y = np.clip(x, 0, w - 1), np.clip(y, 0, h - 1)
    i, j = x.astype(np.int32), y.astype(np.int32)
    u, v = x - i, y - j
    k = j * w + i
    r, b = np.where(i < w - 1, 1, 0).astype(np.int32), np.where(j < h - 1, w, 0).astype(np.int32)
    out = []
    for g in G:
        g = g.ravel()
        p, q = g[k], g[k + b]
        p = p + (g[k + r] - p) * u
        q = q + (g[k + b + r] - q) * u
        out.append(p + (q - p) * v)
    return out


def nette(g, x, y):
    """Lecture qui garde les filaments (Catmull-Rom), tenue entre les quatre voisins pour ne pas créer de liseré"""
    h, w = g.shape
    x, y = np.clip(x, 0, w - 1), np.clip(y, 0, h - 1)
    i, j = x.astype(np.int32), y.astype(np.int32)
    u, v = x - i, y - j
    cu = (u * (-.5 + u * (1 - .5 * u)), 1 + u * u * (-2.5 + 1.5 * u), u * (.5 + u * (2 - 1.5 * u)), u * u * (-.5 + .5 * u))
    cv = (v * (-.5 + v * (1 - .5 * v)), 1 + v * v * (-2.5 + 1.5 * v), v * (.5 + v * (2 - 1.5 * v)), v * v * (-.5 + .5 * v))
    I = [np.clip(i + n, 0, w - 1) for n in (-1, 0, 1, 2)]
    g, out, near = g.ravel(), 0, []
    for m in range(4):
        J, line = np.clip(j + m - 1, 0, h - 1) * w, 0
        for n in range(4):
            q = g[J + I[n]]
            line = line + q * cu[n]
            if m in (1, 2) and n in (1, 2):
                near.append(q)
        out = out + line * cv[m]
    a, b, c, d = near
    return np.clip(out, np.minimum(np.minimum(a, b), np.minimum(c, d)), np.maximum(np.maximum(a, b), np.maximum(c, d)))


def posee(g):
    """L'air sans ses dents de scie : une case sur deux se contredit un peu, et la flamme en prendrait des arêtes de poisson"""
    p = np.pad(g, 1, "edge")
    p = p[:-2] * F(.25) + p[1:-1] * F(.5) + p[2:] * F(.25)
    return p[:, :-2] * F(.25) + p[:, 1:-1] * F(.5) + p[:, 2:] * F(.25)


class Air:
    # Tout ce qui brûle dans la compo. large : sa largeur pour une hauteur de 1 ; fin : cases de couleur dans cette hauteur

    def __init__(self, large, fin=768, graine=1, coeurs=1):
        tout = 1 + HAUT
        self.large, self.graine, self.t = large, graine, 0.0
        self.H, self.h = int(round(fin * tout)), int(round(fin * tout / 3))
        self.W, self.w = int(round(fin * large)), int(round(fin * large / 3))
        self.pas, self.maille = 1.0 / fin, 3.0 / fin    # côté d'une case : couleur, air
        z = lambda h, w: np.zeros((h, w), F)
        self.u, self.v, self.p = (z(self.h, self.w) for _ in range(3))
        self.chaud, self.fume = z(self.H, self.W), z(self.H, self.W)
        self.x, self.y = np.meshgrid((np.arange(self.w, dtype=F) + F(.5)) * F(self.maille), (np.arange(self.h, dtype=F) + F(.5)) * F(self.maille) - F(HAUT))
        self.k = np.zeros((BRAISES, 4), F)              # x, y, âge de 0 à 1, sa graine ; âge 1 : éteinte
        self.k[:, 2] = 1
        self.des = np.random.Generator(np.random.PCG64(graine))
        self.coeurs = max(1, coeurs)
        self.equipe = ThreadPoolExecutor(self.coeurs) if self.coeurs > 1 else None

    def ferme(self):
        if self.equipe:
            self.equipe.shutdown()

    def _bandes(self, f, a, b):
        """f(première ligne, dernière) sur les lignes a à b, en plusieurs morceaux à la fois"""
        n = min(self.coeurs, max(1, (b - a) // 24))
        L = [(a + (b - a) * i // n, a + (b - a) * (i + 1) // n) for i in range(n)]
        if n == 1:
            f(*L[0])
        else:
            list(self.equipe.map(lambda q: f(*q), L))

    # ------------------------------------------------------------ l'air
    def _pousse(self, dt, feu, R):
        """La vitesse : elle se transporte elle-même, tourbillonne, monte avec la chaleur, et suit le foyer"""
        u, v, m, t = self.u, self.v, self.maille, self.t
        curl = np.zeros_like(u)
        curl[1:-1, 1:-1] = ((v[1:-1, 2:] - v[1:-1, :-2]) - (u[2:, 1:-1] - u[:-2, 1:-1])) * F(.5 / m)
        c = abs(curl)
        ex, ey = np.zeros_like(u), np.zeros_like(u)
        ex[:, 1:-1], ey[1:-1] = c[:, 2:] - c[:, :-2], c[2:] - c[:-2]
        q = F(R["turbulence"] * .040 * dt) * np.clip(curl, -60, 60) / (np.sqrt(ex * ex + ey * ey) + F(.01))
        chaleur = np.minimum(self._petite(), F(1.2))
        su, sv, _chaud, _gonfle = feu(self.x, self.y, t)
        nu, nv = np.empty_like(u), np.empty_like(v)
        fu, fv = np.pad(u, 1, "edge"), np.pad(v, 1, "edge")      # un soupçon de viscosité : éteint les dents de scie de la grille
        fu, fv = ((g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]) * F(.055) + g[1:-1, 1:-1] * F(.78) for g in (fu, fv))

        def bande(a, b):
            s = slice(a, b)
            x, y = self.x[s], self.y[s]
            U, V = lit((fu, fv), x / F(m) - F(.5) - u[s] * F(dt / m), (y + F(HAUT)) / F(m) - F(.5) - v[s] * F(dt / m))
            U += ey[s] * q[s]
            V -= ex[s] * q[s]
            k = chaleur[s]
            V -= k * F(2.9 * feu.monte * R["intensite"] * dt)
            onde = np.sin(y * 19 + F(t * 5.1) + 2 * np.sin(x * 9 + F(t * 1.7))) + F(.7) * np.sin(y * 43 + F(t * 10.3) + x * 17) + F(.8 * np.sin(t * 2.3) * np.sin(t * .9 + 1))
            U += F(R["vent"] * dt) * (F(.15) + k) + F(R["turbulence"] * 1.3 * dt) * k * onde
            U += su[s] * F(3.4 * dt)
            V += sv[s] * F(3.4 * dt)
            near = feu.pres(x, y)                       # l'air bouillonne contre ce qui brûle
            if near is not None:
                ax, ay = x * 62 + F(t * 1.3), y * 62 + F(t * 2.6)
                psi, k = bruit(ax, ay), near * F(R["turbulence"] * 9 * dt)
                U += (bruit(ax, ay + F(.35)) - psi) * k
                V += (psi - bruit(ax + F(.35), ay)) * k
            k = F(np.exp(-dt * .35)) * np.minimum(1, 4 / np.maximum(np.sqrt(U * U + V * V), F(1e-4)))
            nu[s], nv[s] = U * k, V * k
        self._bandes(bande, 0, self.h)
        feu.entraine(self.x, self.y, nu, nv, dt)
        return nu, nv, _gonfle

    def _petite(self):
        """La chaleur, à la finesse de l'air"""
        i = lambda n, m: np.minimum((np.arange(n) * 3 + 1), m - 1)
        return self.chaud[np.ix_(i(self.h, self.H), i(self.w, self.W))]

    def _libere(self, u, v, gonfle):
        """La pression rend l'air incompressible, sauf dans le foyer, où les gaz se dilatent. Hors de la grille, elle est nulle : les bords sont ouverts"""
        fu, fv = np.pad(u, 1, "edge"), np.pad(v, 1, "edge")
        div = F(.5) * (fu[1:-1, 2:] - fu[1:-1, :-2] + fv[2:, 1:-1] - fv[:-2, 1:-1]) - gonfle * F(3 * self.maille)
        a, b = np.zeros((self.h + 2, self.w + 2), F), np.zeros((self.h + 2, self.w + 2), F)
        a[1:-1, 1:-1] = self.p
        for _ in range(TOURS):
            q = b[1:-1, 1:-1]
            np.add(a[1:-1, :-2], a[1:-1, 2:], out=q)
            q += a[:-2, 1:-1]
            q += a[2:, 1:-1]
            q -= div
            q *= F(.25)
            a, b = b, a
        self.p = a[1:-1, 1:-1].copy()
        self.u = u - F(.5) * (a[1:-1, 2:] - a[1:-1, :-2])
        self.v = v - F(.5) * (a[2:, 1:-1] - a[:-2, 1:-1])

    # ------------------------------------------------------------ ce qu'il emporte
    def _cadre(self, dt, feu):
        """Les seules lignes et colonnes où il se passe quelque chose"""
        loin = int(4.0 * dt / self.pas) + 4
        x0, y0, x1, y1 = feu.boite()
        M = (self.chaud[::3, ::3] > .002) | (self.fume[::3, ::3] > .002)
        L, C = np.flatnonzero(M.any(1)), np.flatnonzero(M.any(0))
        A = [int((y0 + HAUT) / self.pas) - 2, int((y1 + HAUT) / self.pas) + 3, int(x0 / self.pas) - 2, int(x1 / self.pas) + 3]
        if len(L):
            A = [min(A[0], L[0] * 3 - loin), max(A[1], L[-1] * 3 + loin + 3), min(A[2], C[0] * 3 - loin), max(A[3], C[-1] * 3 + loin + 3)]
        return max(0, A[0]), min(self.H, A[1]), max(0, A[2]), min(self.W, A[3])

    def _grain(self, a, b, c, d):
        """Un hasard par case, un autre à chaque pas"""
        n = int(self.t * 9973)
        return DES[((np.arange(a, b)[:, None] * 57 + n * 31 & 255) << 8) | (np.arange(c, d) * 101 + (np.arange(a, b)[:, None] >> 3) * 13 + n & 255)]

    def _emporte(self, dt, feu, R):
        a, b, c, d = self._cadre(dt, feu)
        chaud, fume = np.zeros_like(self.chaud), np.zeros_like(self.fume)
        if b <= a or d <= c:
            self.chaud, self.fume = chaud, fume
            return
        r, t, air = F(1 / 3), self.t, (posee(self.u), posee(self.v))
        vite = 1 / max(R["vie"] * feu.vie, .05)

        def bande(e, f):
            J, I = np.meshgrid(np.arange(e, f, dtype=F), np.arange(c, d, dtype=F), indexing="ij")
            u, v = lit(air, (I + F(.5)) * r - F(.5), (J + F(.5)) * r - F(.5))
            k = F(dt / self.pas)
            u, v = lit(air, (I + F(.5) - u * k * F(.5)) * r - F(.5), (J + F(.5) - v * k * F(.5)) * r - F(.5))
            X, Y = I - u * k, J - v * k
            dedans = (X > -1) & (X < self.W) & (Y > -1) & (Y < self.H)
            q = nette(self.chaud, X, Y) * dedans
            q = np.maximum(0, q - F(dt * vite) * (F(.26) + F(1.4) * q))
            meurt = lisse(F(0), F(.06), q) * (1 - lisse(F(.08), F(.22), q))      # la fumée naît là où la flamme s'éteint
            x, y = (I + F(.5)) * F(self.pas), (J + F(.5)) * F(self.pas) - F(HAUT)
            s, = lit((self.fume,), X, Y)
            s1, = lit((self.fume,), X + 1, Y + 1)
            s2, = lit((self.fume,), X - 1, Y - 1)
            s = (s * F(.78) + (s1 + s2) * F(.11)) * dedans
            bouffee = bruit(x * 38 + F(t * .6), y * 38 + F(t * 2.4)) if meurt.any() else 0
            s = np.maximum(0, s * F(np.exp(-dt * .55)) + F(dt * 4.2) * meurt * bouffee * bouffee - F(dt * .015))
            pas = (np.arange(PASSAGES, dtype=F)[:, None, None] + self._grain(e, f, c, d)) * F(dt / PASSAGES)
            g = sum(feu(x, y, t, u * n, v * n)[2] for n in pas) / F(PASSAGES)      # ce que l'air a traversé pendant ce pas : sans cela, chaque pas laisserait sa marche dans la flamme
            q += np.maximum(0, g * F(1.5 * min(R["intensite"], 1.4)) - q) * F(1 - np.exp(-dt * 30))
            chaud[e:f, c:d], fume[e:f, c:d] = q, s
        self._bandes(bande, a, b)
        self.chaud, self.fume = chaud, fume

    def _braises(self, dt, feu, R):
        k, des = self.k, self.des
        D = des.random((BRAISES, 4), F)
        mort = k[:, 2] >= 1
        u, v = lit((self.u, self.v), k[:, 0] / F(self.maille) - F(.5), (k[:, 1] + F(HAUT)) / F(self.maille) - F(.5))
        t = self.t * 3 + k[:, 3] * 40
        k[:, 0] += (u * .85 + (np.sin(t + k[:, 1] * 30) + .6 * np.sin(t * 2.3)) * .07) * dt
        k[:, 1] += (v * .85 + (-1.3 + .5 * np.cos(t * 1.4)) * .07) * dt
        k[:, 2] += dt / (.9 + 2.2 * k[:, 3])
        k[(k[:, 1] < -HAUT) | (k[:, 0] < 0) | (k[:, 0] > self.large), 2] = 1
        ne = mort & (D[:, 0] < dt * .9 * R["intensite"])
        if ne.any():
            k[ne, 0], k[ne, 1] = feu.nait(D[ne, 1], D[ne, 2])
            k[ne, 2], k[ne, 3] = 0, D[ne, 3]
        k[mort & ~ne, 2] = 1

    def avance(self, dt, feu, R):
        """Un pas de dt secondes. feu : ce qui brûle (fx_feu_foyer.py) ; R : intensite, vent, turbulence, vie"""
        self.t += dt
        self._libere(*self._pousse(dt, feu, R))
        self._emporte(dt, feu, R)
        self._braises(dt, feu, R)
