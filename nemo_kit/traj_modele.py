"""Trajectoire : où en est le calque à chaque instant, à partir des clés"""
import math
import bpy
import numpy as np
from .traj_cles import BASE, N

_S = np.linspace(0, 1, N + 1)
_B = np.stack([(1 - _S) ** 3, 3 * _S * (1 - _S) ** 2, 3 * _S ** 2 * (1 - _S), _S ** 3], 1)


# ---------------------------------------------------------------- le modèle
def solve(a, b, u, v):
    """Courbe de temps cubique 0, u, v, 1 → le paramètre où elle vaut t = a / b"""
    t, lo, hi = max(0.0, min(1.0, a / b)), 0.0, 1.0
    for _n in range(40):
        q = (lo + hi) / 2
        if 3 * q * (1 - q) ** 2 * u + 3 * q * q * (1 - q) * v + q ** 3 < t:
            lo = q
        else:
            hi = q
    return (lo + hi) / 2


def split(P, q):
    """De Casteljau : la même courbe en deux morceaux"""
    a, b, c = (P[i] + (P[i + 1] - P[i]) * q for i in range(3))
    d, e = a + (b - a) * q, b + (c - b) * q
    m = d + (e - d) * q
    return [P[0], a, d, m], [m, e, c, P[3]]


def elastic(t, n, easing):
    """Courbe élastique de Blender avec ses réglages d'origine : les nôtres sont pris par les tangentes"""
    def out(t):
        return 1.0 if t >= 1 else 0.0 if t <= 0 else 2 ** (-10 * t) * math.sin((t * n - 4.1 / 4) * 2 * math.pi / 4.1) + 1
    return 1 - out(1 - t) if easing == 1 else (out(2 * t - 1) + 1) / 2 if easing == 3 and t > .5 else (1 - out(1 - 2 * t)) / 2 if easing == 3 else out(t)


class Seg:
    """Entre deux clés : une courbe de Bézier dans l'espace, parcourue selon p, la part de longueur déjà faite"""

    def __init__(self, f0, f1, A, B, a, b, rows, z=(0.0, 0.0)):
        self.f0, self.f1, self.P = f0, f1, np.array([A, A + a, B + b, B])
        self.rows = rows                                # {composante: (clé de départ, clé d'arrivée)}
        d = B - A
        self.chord = np.array([d[0], d[1], z[1] - z[0]])
        self.bent = bool(np.abs(a).max() + np.abs(b).max() > 1e-6)
        self.pts = _B @ self.P
        w = np.hypot(*np.diff(self.pts, axis=0).T)
        self.arc = np.concatenate([[0], np.cumsum(w)])
        flat_len = float(np.linalg.norm(self.chord))
        self.L = float(self.arc[-1]) if self.bent else flat_len
        self.loop = flat_len < .01 or flat_len < self.L * .002        # le chemin revient à son départ : pas de ligne droite à suivre
        self.vec = np.array([self.L, 0, 0]) if self.loop else self.chord          # ce que parcourent les courbes X, Y, Z pour p de 0 à 1

    def kind(self):
        i = next(iter(self.rows))
        return int(self.rows[i][0][8])

    def grip(self, side):
        """Poignée de temps d'une clé : (part de la durée, part de la longueur), comptées depuis cette clé"""
        n, den = 0.0, float(self.vec @ self.vec)
        reach, w = 0.0, 0.0
        for i, (r0, r1) in self.rows.items():
            r, h = (r0, 4) if side > 0 else (r1, 2)
            n += (r[h + 1] - r[1]) * self.vec[i]
            k = abs(self.vec[i]) + 1e-9
            reach, w = reach + k * abs(r[h] - r[0]), w + k
        return reach / w / (self.f1 - self.f0), abs(n / den) * (1 if n * side >= 0 else -1) if den > 1e-12 else 0.0

    def p(self, f, value):
        """value(i, f) lit la courbe i, sans ses modificateurs"""
        k = self.kind()
        if k == 0:
            return 1.0 if f >= self.f1 - 1e-6 else 0.0
        t = (f - self.f0) / (self.f1 - self.f0)
        i = next(iter(self.rows))
        if k not in (0, 1, 2) and int(self.rows[i][0][8]) == ELASTIC():
            return elastic(t, self.f1 - self.f0, int(self.rows[i][0][9]))
        if not self.loop:
            v = [(value(i, f) - r0[1]) * self.vec[i] for i, (r0, _r) in self.rows.items()]
            return float(sum(v) / (self.vec @ self.vec))
        if k != 2:
            return t
        return float(self.timing()(t))

    def timing(self):
        (u, a), (v, b) = self.grip(1), self.grip(-1)
        if u + v > 1:
            u, v = u / (u + v), v / (u + v)
        a, b = max(-.5, min(1.5, a)), max(-.5, min(1.5, b))

        def run(t):
            q = solve(t, 1, u, 1 - v)
            return 3 * q * (1 - q) ** 2 * a + 3 * q * q * (1 - q) * (1 - b) + q ** 3
        return run

    def s(self, p):
        return float(np.interp(p * self.L, self.arc, _S)) if self.bent else p

    def pos(self, p):
        """Point du chemin ; au-delà des bouts, tout droit dans l'élan"""
        A, B = self.P[0], self.P[3]
        if not self.bent:
            return A + (B - A) * p
        if 0 <= p <= 1:
            s = self.s(p)
            b = np.array([(1 - s) ** 3, 3 * s * (1 - s) ** 2, 3 * s * s * (1 - s), s ** 3])
            return b @ self.P
        a, b = (self.pts[0], self.pts[1]) if p < 0 else (self.pts[-2], self.pts[-1])
        w = (b - a) / max(float(np.hypot(*(b - a))), 1e-9)
        return A + w * p * self.L if p < 0 else B + w * (p - 1) * self.L

    def line(self, f, value, p):
        """Où en sont les courbes X et Y"""
        return np.array([value(i, f) if i in self.rows else self.P[0][i] for i in (0, 1)])

    def rate(self, side):
        """Vitesse à la clé, en unités par image ; None quand elle ne se lit pas dans les poignées"""
        k = self.kind()
        if k == 0:
            return 0.0
        if k == 1:
            return self.L / (self.f1 - self.f0)
        if k == 2:
            u, a = self.grip(side)
            return a * self.L / max(u * (self.f1 - self.f0), 1e-6) if u > 1e-5 else None


_elastic = [None]


def ELASTIC():
    if _elastic[0] is None:
        _elastic[0] = bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["ELASTIC"].value
    return _elastic[0]


class Model:
    def __init__(self, R, still):
        """R : photographie des courbes ; still : position des composantes sans clé"""
        self.R = R
        self.F = sorted({round(float(x), 3) for i in (0, 1) if i in R for x in R[i][:, 0]})
        self.at = {i: {round(float(r[0]), 3): r for r in a} for i, a in R.items()}
        self.still, self.segs = still, []
        for f0, f1 in zip(self.F, self.F[1:]):
            A, B, a, b, rows = np.zeros(2), np.zeros(2), np.zeros(2), np.zeros(2), {}
            for i in (0, 1, 2):
                r0, r1 = (self.at.get(i, {}).get(f) for f in (f0, f1))
                if i < 2:
                    A[i], B[i] = (r[1] if r is not None else self.guess(i, f) for r, f in ((r0, f0), (r1, f1)))
                    a[i] = r0[6] - BASE if r0 is not None and r0[6] > 512 else 0
                    b[i] = r1[7] - BASE if r1 is not None and r1[7] > 512 else 0
                if r0 is not None and r1 is not None:
                    rows[i] = r0, r1
            if rows:
                z = tuple(rows[2][n][1] for n in (0, 1)) if 2 in rows else (0, 0)
                self.segs.append(Seg(f0, f1, A, B, a, b, rows, z))

    def guess(self, i, f):
        a = self.R.get(i)
        return float(np.interp(f, a[:, 0], a[:, 1])) if a is not None else self.still[i]

    def seg(self, f, side=1):
        """Tronçon qui contient f ; sur une clé, celui d'après (1) ou d'avant (-1)"""
        for s in self.segs:
            if (s.f0 - .005 <= f < s.f1 - .005) if side > 0 else (s.f0 + .005 < f <= s.f1 + .005):
                return s
        return None

    def length(self):
        return sum(s.L for s in self.segs)


def bezier(a, b):
    """Valeur entre deux clés de Bézier photographiées, avec la même correction que Blender"""
    x0, y0, x3, y3 = a[0], a[1], b[0], b[1]
    n, h, g = x3 - x0, a[4] - x0, x3 - b[2]
    k = n / (h + g) if h + g > n else 1.0
    h, g, dy, ey = h * k, g * k, (a[5] - y0) * k, (b[3] - y3) * k

    def at(f):
        q = solve(f - x0, n, h / n, 1 - g / n)
        return (1 - q) ** 3 * y0 + 3 * q * (1 - q) ** 2 * (y0 + dy) + 3 * q * q * (1 - q) * (y3 + ey) + q ** 3 * y3
    return at


def reader(M):
    """Lit les courbes d'une photographie qui n'existe plus dans Blender (Bézier, droite, maintien)"""
    def value(i, f):
        a = M.R[i]
        n = int(np.clip(np.searchsorted(a[:, 0], f, "right") - 1, 0, len(a) - 1))
        if n == len(a) - 1 or a[n][8] == 0:
            return float(a[n][1])
        if a[n][8] == 2:
            return float(bezier(a[n], a[n + 1])(f))
        return float(a[n][1] + (a[n + 1][1] - a[n][1]) * (f - a[n][0]) / (a[n + 1][0] - a[n][0]))
    return value
