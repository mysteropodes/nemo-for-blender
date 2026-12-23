"""Trajectoire et vitesse séparées, comme dans After.
Les courbes X et Y ne disent plus que l'allure, en ligne droite d'une clé à l'autre ; la forme du chemin tient dans deux tangentes par clé.
Les tangentes se rangent dans la clé (réglages « amplitude » et « period », qui ne servent qu'aux courbes élastiques) : elles la suivent partout.
L'écart entre la ligne droite et le chemin est calculé image par image et posé en pilote natif sur le décalage du calque :
le fichier joue donc juste sans l'extension, et au rendu avec flou de mouvement."""
import json
import math
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty
from mathutils import Vector
from . import exprs, keylabels
from .units import T, gesture, in_comp

KEY, BASE, N = "ak_traj", 1024.0, 64
OFF = "delta_location"
_S = np.linspace(0, 1, N + 1)
_B = np.stack([(1 - _S) ** 3, 3 * _S * (1 - _S) ** 2, 3 * _S ** 2 * (1 - _S), _S ** 3], 1)
_cache, _busy, _held = {}, [False], {}


# ---------------------------------------------------------------- les clés
def curves(o):
    return {fc.array_index: fc for fc in T().curves_of(o) if fc.data_path == "location" and len(fc.keyframe_points)} if T() else {}


def on(o):
    return o is not None and KEY in o


def flat(k):
    return k.amplitude < 512


def tangent(k):
    """(entrante, sortante) d'une composante"""
    return (0.0, 0.0) if flat(k) else (k.period - BASE, k.amplitude - BASE)


def put(k, a, b):
    k.period, k.amplitude = BASE + a, BASE + b


def key_at(fc, f):
    return next((k for k in fc.keyframe_points if abs(k.co.x - f) < .02), None) if fc else None


def tangents(o, f, C=None):
    """Les deux tangentes d'une clé, en décalages [entrante, sortante]"""
    C = C or curves(o)
    out = [Vector((0, 0, 0)), Vector((0, 0, 0))]
    for i in (0, 1):
        k = key_at(C.get(i), f)
        if k:
            out[0][i], out[1][i] = tangent(k)
    return out


def set_tangents(o, f, a=None, b=None, C=None):
    C = C or curves(o)
    for i in (0, 1):
        k = key_at(C.get(i), f)
        if k:
            x, y = tangent(k)
            put(k, x if a is None else a[i], y if b is None else b[i])


ATTR = (("co", 2), ("handle_left", 2), ("handle_right", 2), ("amplitude", 1), ("period", 1), ("interpolation", 1), ("easing", 1), ("back", 1))


def read(o):
    """Photographie des courbes de position : {composante: tableau (clé, 11 valeurs)}"""
    out = {}
    for i, fc in curves(o).items():
        n, cols = len(fc.keyframe_points), []
        for a, w in ATTR:
            q = np.zeros(n * w, np.int32 if a in ("interpolation", "easing") else np.float32)
            fc.keyframe_points.foreach_get(a, q)
            cols.append(q.reshape(n, w).astype(np.float64))
        out[i] = np.concatenate(cols, 1)
    return out


def pack(o, R):
    end = bpy.context.scene.frame_end if any(m.type == "CYCLES" for fc in curves(o).values() for m in fc.modifiers) else 0
    mods = sum(hash((m.type, m.mute, getattr(m, "mode_after", ""), getattr(m, "mode_before", ""))) % 9973 for fc in curves(o).values() for m in fc.modifiers if not m.name.startswith("AK net"))
    return np.concatenate([[end, mods]] + [np.concatenate([[i, len(a)], a.ravel()]) for i, a in sorted(R.items())])


def unpack(v):
    v, out, p = np.asarray(v, np.float64), {}, 2
    while p < len(v):
        i, n = int(v[p]), int(v[p + 1])
        out[i] = v[p + 2:p + 2 + n * 11].reshape(n, 11)
        p += 2 + n * 11
    return out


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


def model(o):
    R = read(o)
    key = o.as_pointer()
    sig = pack(o, R).tobytes() + repr([round(v, 5) for v in o.location]).encode()
    if key in _cache and _cache[key][0] == sig:
        return _cache[key][1]
    if len(_cache) > 60:
        _cache.clear()
    M = Model(R, tuple(o.location))
    _cache[key] = sig, M
    return M


def offset(o, f):
    """Écart entre la ligne droite et le chemin, lu dans les pilotes"""
    out = Vector((0, 0, 0))
    if on(o) and exprs.on(o, "location"):               # les pilotes portent l'expression : la courbure est gardée à part
        if o.name not in exprs._off:
            exprs._off[o.name] = rows(o, curves(o))
        X, Y = exprs._off[o.name]
        return Vector((*(float(np.interp(f, X, [y[i] for y in Y])) for i in (0, 1)), 0)) if X else out
    if on(o) and o.animation_data:
        for d in o.animation_data.drivers:
            if d.data_path == OFF and d.array_index < 2:
                out[d.array_index] = d.evaluate(f)
    return out


def values(o):
    C = curves(o)
    return lambda i, f: C[i].evaluate(f)


def pace(o, f, side=0, M=None):
    """Vitesse le long du chemin à l'image f, en unités par image"""
    M = M or model(o)
    s = M.seg(f, side or 1)
    if s is None:
        return 0.0
    if side and abs(f - (s.f0 if side > 0 else s.f1)) < .01:
        r = s.rate(side)
        if r is not None:
            return abs(r)
    v, a, b = values(o), max(s.f0, f - .05), min(s.f1, f + .05)
    return abs(s.p(b, v) - s.p(a, v)) / max(b - a, 1e-6) * s.L


# ---------------------------------------------------------------- passer un calque au nouveau régime
def bends(o):
    """Ancien calque dont les poignées X et Y courbent déjà le chemin"""
    C = curves(o)
    if on(o) or 0 not in C or 1 not in C or any(m.type in ("GENERATOR", "FNGENERATOR") for fc in C.values() for m in fc.modifiers):
        return False
    a, b = C[0].keyframe_points, C[1].keyframe_points
    if len(a) != len(b) or len(a) < 2:
        return False
    for i in range(len(a) - 1):
        if a[i].interpolation != "BEZIER":
            continue
        d = b[i + 1].co.y - b[i].co.y, a[i].co.y - a[i + 1].co.y
        n = math.hypot(*d)
        for p, q in ((a[i].handle_right.y - a[i].co.y, b[i].handle_right.y - b[i].co.y), (a[i + 1].handle_left.y - a[i + 1].co.y, b[i + 1].handle_left.y - b[i + 1].co.y)):
            if (abs(p * d[0] + q * d[1]) / n if n > 1e-4 else math.hypot(p, q)) > .02:
                return True
    return False


def same_pace(s, u, v, a, b):
    """Les deux poignées de temps qui rendent au mieux l'ancienne allure : mêmes vitesses aux clés, influences ajustées"""
    q = _S
    B1, B2, B3 = 3 * q * (1 - q) ** 2, 3 * q * q * (1 - q), q ** 3
    t = B1 * u + B2 * (1 - v) + B3
    goal, ra, rb = np.interp(np.linspace(0, 1, 41), t, s.arc / max(s.L, 1e-9)), a / max(u, 1e-4), b / max(v, 1e-4)
    best, step = (1e9, u, v), .2
    for _n in range(5):
        _e, cu, cv = best
        for x in np.linspace(cu - step, cu + step, 9):
            for y in np.linspace(cv - step, cv + step, 9):
                if .02 <= x and .02 <= y and x + y <= 1:
                    e = float(np.abs(np.interp(np.linspace(0, 1, 41), B1 * x + B2 * (1 - y) + B3, B1 * ra * x + B2 * (1 - rb * y) + B3) - goal).max())
                    if e < best[0]:
                        best = e, x, y
        step /= 3
    _e, x, y = best
    return (x, ra * x), (y, rb * y)


def adopt(o):
    """Le chemin dessiné par les poignées devient des tangentes ; la vitesse au passage de chaque clé reste la même"""
    C = curves(o)
    if on(o) or not C or not (0 in C or 1 in C):
        return on(o)
    if 0 not in C or 1 not in C:                        # une seule composante animée : l'autre reçoit les mêmes clés
        have, miss = (0, 1) if 0 in C else (1, 0)
        for k in list(C[have].keyframe_points):
            o.keyframe_insert("location", index=miss, frame=k.co.x)
        C = curves(o)
        for k, q in zip(C[have].keyframe_points, C[miss].keyframe_points):
            q.co.y, q.interpolation = o.location[miss], k.interpolation
            q.handle_left_type = q.handle_right_type = "FREE"
            q.handle_left, q.handle_right = (k.handle_left.x, q.co.y), (k.handle_right.x, q.co.y)
    F = sorted({round(k.co.x, 3) for i in (0, 1) for k in C[i].keyframe_points})
    for i in (0, 1):                                    # mêmes instants des deux côtés
        for f in F:
            if not key_at(C[i], f):
                C[i].keyframe_points.insert(f, C[i].evaluate(f), options={"FAST"})
        C[i].update()
    tan = {f: [np.zeros(2), np.zeros(2)] for f in F}
    for f0, f1 in zip(F, F[1:]):
        A, B = ([key_at(C[i], f) for i in (0, 1)] for f in (f0, f1))
        if A[0].interpolation != "BEZIER" and A[1].interpolation != "BEZIER":
            continue
        a, b = (np.array([getattr(k, h).y - k.co.y for k in K]) for K, h in ((A, "handle_right"), (B, "handle_left")))
        d = np.array([q.co.y - k.co.y for k, q in zip(A, B)])
        n = float(np.hypot(*d))
        off = max(abs(v[0] * d[1] - v[1] * d[0]) / n if n > 1e-4 else float(np.hypot(*v)) for v in (a, b))
        if off > 1e-3:
            tan[f0][1], tan[f1][0] = a, b
    for f in F:
        for i in (0, 1):
            put(key_at(C[i], f), tan[f][0][i], tan[f][1][i])
    M = Model(read(o), tuple(o.location))
    for s in M.segs:
        if s.bent:
            n = s.f1 - s.f0
            u, v = (key_at(C[0], s.f0).handle_right.x - s.f0) / n, (s.f1 - key_at(C[0], s.f1).handle_left.x) / n
            u, v = (u / max(1, u + v), v / max(1, u + v))
            (u, a), (v, b) = same_pace(s, u, v, *(float(np.hypot(*t)) / max(s.L, 1e-9) for t in (tan[s.f0][1], tan[s.f1][0])))
            for f, h, x, part, sign in ((s.f0, "handle_right", s.f0 + u * n, a, 1), (s.f1, "handle_left", s.f1 - v * n, b, -1)):
                for i in s.rows:
                    if i < 2:
                        k = key_at(C[i], f)
                        k.handle_left_type = k.handle_right_type = "FREE"
                        setattr(k, h, (x, k.co.y + sign * part * s.vec[i]))
    for fc in C.values():
        fc.update()
    o[KEY] = [0.0]
    settle(o, True)
    return True


def guard(objs):
    """Avant de changer une allure : que le chemin courbe n'en souffre pas"""
    for o in objs:
        if o.animation_data and bends(o):
            try:
                adopt(o)
            except AttributeError:                      # Blender interdit d'écrire pendant un dessin : au prochain passage
                return


def forget(o):
    """Le calque n'a plus de position animée"""
    held = exprs.on(o, "location")
    d = offset(o, bpy.context.scene.frame_current) if held else o.delta_location.copy()
    for i in (0, 1):
        o.location[i] += d[i]
        if not held:
            o.driver_remove(OFF, i)
            o.delta_location[i] = 0
    exprs._off.pop(o.name, None)
    del o[KEY]


# ---------------------------------------------------------------- tenir à jour
def insert(o, old, C):
    """Une clé ajoutée au milieu garde la forme du chemin : on coupe la courbe à cet endroit, l'allure aussi"""
    fresh = sorted({round(k.co.x, 3) for i in (0, 1) if i in C for k in C[i].keyframe_points} - {round(k.co.x, 3) for i in (0, 1) if i in C for k in C[i].keyframe_points if not flat(k)})
    if not fresh:
        return False
    M = Model(old, tuple(o.location)) if old else None
    value = reader(M) if M else None
    for s in M.segs if M else ():
        mine = [f for f in fresh if s.f0 + .01 < f < s.f1 - .01]
        if not mine or not all(key_at(C.get(i), f) for f in (s.f0, s.f1) for i in s.rows if i < 2):
            continue
        P, T0, at_f, at_p = [np.array(v) for v in s.P], None, s.f0, 0.0
        if s.kind() == 2:
            (u, a), (v, b) = s.grip(1), s.grip(-1)
            n = s.f1 - s.f0
            T0 = [np.array(q) for q in ((s.f0, 0.0), (s.f0 + u * n, a), (s.f1 - v * n, 1 - b), (s.f1, 1.0))]
        s_done, pieces = 0.0, []
        for f in mine:
            p = s.p(f, value)
            q = max(0.0, min(1.0, (s.s(max(0, min(1, p))) - s_done) / max(1 - s_done, 1e-9)))
            left, P = split(P, q)
            s_done += (1 - s_done) * q
            tl = None
            if T0 is not None:
                w = (T0[0][0], T0[1][0], T0[2][0], T0[3][0])
                tl, T0 = split(T0, solve(f - w[0], w[3] - w[0], (w[1] - w[0]) / (w[3] - w[0]), (w[2] - w[0]) / (w[3] - w[0])))
            pieces.append((at_f, f, left, tl))
            here = s.pos(p)
            for i in (0, 1):
                k = key_at(C.get(i), f)
                if k:
                    e = here[i] - s.line(f, value, p)[i]
                    k.co.y, k.handle_left.y, k.handle_right.y = k.co.y + e, k.handle_left.y + e, k.handle_right.y + e
            at_f, at_p = f, p
        pieces.append((at_f, s.f1, P, T0))
        for f0, f1, Q, _t in pieces:
            for i in (0, 1):
                a, b = key_at(C.get(i), f0), key_at(C.get(i), f1)
                if a and b:
                    put(a, tangent(a)[0], float(Q[1][i] - Q[0][i]))
                    put(b, float(Q[2][i] - Q[3][i]), tangent(b)[1])
        R = Model(read(o), tuple(o.location))
        kind = {0: "CONSTANT", 1: "LINEAR", 2: "BEZIER"}.get(s.kind())
        for f0, f1, _q, tl in pieces:
            g = R.seg(f0 + .02)
            for i in g.rows if g and kind else ():
                a, b = key_at(C[i], f0), key_at(C[i], f1)
                a.interpolation = kind
                if tl is not None:
                    n = max(tl[3][1] - tl[0][1], 1e-6)
                    for k in (a, b):
                        k.handle_left_type = k.handle_right_type = "FREE"
                    a.handle_right = tl[1][0], a.co.y + (tl[1][1] - tl[0][1]) / n * g.vec[i]
                    b.handle_left = tl[2][0], b.co.y + (tl[2][1] - tl[3][1]) / n * g.vec[i]
    for f in fresh:                                     # au-delà des clés connues : un angle, en ligne droite
        for i in (0, 1):
            k = key_at(C.get(i), f)
            if k and flat(k):
                put(k, 0, 0)
    return True


def roving(k):
    return round((k.back - keylabels.REST) / keylabels.STEP) & 16 > 0


def set_roving(k, yes):
    n = max(0, round((k.back - keylabels.REST) / keylabels.STEP))
    k.back = keylabels.REST + ((n & ~16) | (16 if yes else 0)) * keylabels.STEP


def rove(o, C):
    """Clés flottantes : leur instant se cale pour que la vitesse coule sans à-coup entre les deux clés fixes qui les entourent"""
    lead = C.get(0) or C.get(1)
    K = list(lead.keyframe_points)
    if not any(roving(k) for k in K):
        o.pop("ak_rove", None)
        return
    for k in (K[0], K[-1]):
        if roving(k):
            for fc in C.values():
                q = key_at(fc, k.co.x)
                if q:
                    set_roving(q, False)
    try:
        was = json.loads(o.get("ak_rove", "[]"))
    except ValueError:
        was = []
    M, runs, i, note = Model(read(o), tuple(o.location)), [], 0, []
    F = [round(k.co.x, 3) for k in K]
    while i < len(K) - 1:
        j = i + 1
        while j < len(K) - 1 and roving(K[j]):
            j += 1
        if j > i + 1:
            runs.append((i, j))
        i = j
    for n, (i, j) in enumerate(runs):
        S = [M.seg(f + .004) for f in F[i:j]]
        if any(s is None for s in S):
            continue
        f0, f1, L = F[i], F[j], sum(s.L for s in S)
        if L < 1e-6:
            continue
        ends = []
        for s, side in ((S[0], 1), (S[-1], -1)):
            u, a = s.grip(side) if s.kind() == 2 else (1 / 3, 1 / 3)
            now = [round(u * (s.f1 - s.f0), 3), round(a * s.L, 4)]
            m = was[n][0 if side > 0 else 1] if n < len(was) else None
            if m and m["span"] == j - i and all(abs(x - y) < 2e-2 * max(1, abs(y)) for x, y in zip(now, m["now"])) and s.kind() == 2:
                ends.append(tuple(m["full"]))            # rien n'a changé de ce côté depuis notre dernier passage
            else:                                       # influence donnée par l'utilisateur : elle vaut pour tout le trajet
                rate = a * s.L / max(u * (s.f1 - s.f0), 1e-6) if s.kind() == 2 else None
                ends.append((u, None if rate is None else rate / (L / (f1 - f0))))
        if S[0].kind() != 2:                            # allure droite : la même du début à la fin
            ends = [(1 / 3, 1.0), (1 / 3, 1.0)]
        (u, a), (v, b) = ((q[0], 1.0 if q[1] is None else q[1]) for q in ends)
        a, b = min(a, 1 / max(u, 1e-3)), min(b, 1 / max(v, 1e-3))
        W = [np.array(q) for q in ((f0, 0.0), (f0 + u * (f1 - f0), a * u), (f1 - v * (f1 - f0), 1 - b * v), (f1, 1.0))]
        done, full, new = 0.0, list(W), [f0]
        parts = []
        for s in S[:-1]:
            done += s.L / L
            lo, hi = 0.0, 1.0
            for _q in range(40):
                q = (lo + hi) / 2
                y = (1 - q) ** 3 * W[0][1] + 3 * q * (1 - q) ** 2 * W[1][1] + 3 * q * q * (1 - q) * W[2][1] + q ** 3 * W[3][1]
                lo, hi = (q, hi) if y < done else (lo, q)
            left, W = split(W, (lo + hi) / 2)
            parts.append(left)
            new.append(float(left[3][0]))
        parts.append(W)
        for c, fc in C.items():
            Q = [key_at(fc, f) for f in F[i:j + 1]]
            for k, x in zip(Q, new + [f1]):
                if k:
                    k.handle_left_type = k.handle_right_type = "FREE"
                    k.co.x = x
            for s, w, k, q in zip(S, parts, Q, Q[1:]):
                if k and q:
                    k.interpolation, h = "BEZIER", max(s.L / L, 1e-9)
                    k.handle_right = w[1][0], k.co.y + (w[1][1] - w[0][1]) / h * s.vec[c]
                    q.handle_left = w[2][0], q.co.y + (w[2][1] - w[3][1]) / h * s.vec[c]
            fc.update()
        F[i:j + 1] = [round(x, 3) for x in new + [f1]]
        w0, w1 = parts[0], parts[-1]
        note.append([{"span": j - i, "now": [round(w0[1][0] - w0[0][0], 3), round((w0[1][1] - w0[0][1]) * L, 4)], "full": [u, a]},
                     {"span": j - i, "now": [round(w1[3][0] - w1[2][0], 3), round((w1[3][1] - w1[2][1]) * L, 4)], "full": [v, b]}])
        M = Model(read(o), tuple(o.location))
    o["ak_rove"] = json.dumps(note)


def rows(o, C):
    """Écart entre la droite et le chemin, image par image"""
    M = Model(read(o), tuple(o.location))
    _cache.clear()
    mute = [m for fc in C.values() for m in fc.modifiers if not m.mute]
    X, Y = [], []
    if any(s.bent for s in M.segs):
        for m in mute:
            m.mute = True
        try:
            v = lambda i, f: C[i].evaluate(f)
            for s in M.segs:
                n0, n1 = math.ceil(s.f0 + 1e-3), math.floor(s.f1 - 1e-3)
                X.append(s.f0)
                Y.append((0.0, 0.0))
                for f in range(n0, n1 + 1) if s.bent else ():
                    p = s.p(f, v)
                    X.append(f)
                    Y.append(tuple(s.pos(p) - s.line(f, v, p)))
                if s.kind() == 0:                       # maintien : l'écart ne glisse pas vers la clé suivante
                    X.append(s.f1 - .001)
                    Y.append((0.0, 0.0))
            X.append(M.segs[-1].f1)
            Y.append((0.0, 0.0))
        finally:
            for m in mute:
                m.mute = False
        cyc = next((m for fc in C.values() for m in fc.modifiers if m.type == "CYCLES" and not m.mute), None)
        if cyc:
            X, Y = tile(X, Y, cyc, bpy.context.scene)
    return X, Y


def bake(o, C):
    """Écrit l'écart image par image dans les deux pilotes"""
    X, Y = rows(o, C)
    if exprs.on(o, "location"):
        exprs._off[o.name] = X, Y
        exprs._deps.pop((o.name, "location"), None)
        return
    exprs._off.pop(o.name, None)
    drv = {d.array_index: d for d in o.animation_data.drivers if d.data_path == OFF}
    for i in (0, 1):
        d = drv.get(i)
        if not X:
            if d:
                o.driver_remove(OFF, i)
            o.delta_location[i] = 0
            continue
        if d is None:
            d = o.driver_add(OFF, i)
            d.driver.type, d.driver.expression, d.extrapolation = "SCRIPTED", "frame", "CONSTANT"
        P = d.keyframe_points
        if len(P) != len(X):
            P.clear()
            P.add(len(X))
        P.foreach_set("co", [w for x, y in zip(X, Y) for w in (x, y[i])])
        P.foreach_set("interpolation", [1] * len(X))
        d.update()
        o.delta_location[i] = d.evaluate(bpy.context.scene.frame_current_final)
    o.update_tag()


def tile(X, Y, cyc, sc):
    """Boucles d'After (cycle, va-et-vient, avec décalage) : l'écart se répète avec elles"""
    a, b = X[0], X[-1]
    n, ox, oy = b - a, list(X), list(Y)
    side = []
    for mode, k0, step, stop in ((cyc.mode_after, 1, 1, lambda k: a + k * n > sc.frame_end + 1), (cyc.mode_before, -1, -1, lambda k: a + (k + 1) * n < sc.frame_start - 1)):
        k = k0
        while mode != "NONE" and n > .5 and not stop(k) and abs(k) < 2000:
            back = mode == "MIRROR" and k % 2
            side.append((k, [(2 * b - x + (k - 1) * n, y) for x, y in zip(reversed(ox), reversed(oy))] if back else [(x + k * n, y) for x, y in zip(ox, oy)]))
            k += step
    out = [q for _k, L in sorted(side + [(0, list(zip(ox, oy)))], key=lambda q: q[0]) for q in L]
    clean = [q for i, q in enumerate(out) if not i or q[0] > out[i - 1][0] + 1e-6]
    return [q[0] for q in clean], [q[1] for q in clean]


def settle(o, force=False):
    """Recalcule le chemin si une clé a changé, d'où que vienne le changement"""
    C = curves(o)
    if not C or not (0 in C or 1 in C):
        forget(o)
        return True
    now, old = pack(o, read(o)), np.asarray(o[KEY], np.float64)
    if not force and len(now) == len(old) and np.array_equal(now, old):
        return False
    _busy[0] = True
    try:
        if insert(o, unpack(old) if len(old) > 2 else None, C):
            for fc in C.values():
                fc.update()
        rove(o, C)
        bake(o, C)
        o[KEY] = pack(o, read(o)).tolist()
    finally:
        _busy[0] = False
    return True


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    if _busy[0] or not T() or not hasattr(scene, "objects"):
        return
    L = [o for o in scene.objects if o and KEY in o]
    if L and gesture():
        for o in L:
            preview(o)
        if not bpy.app.timers.is_registered(_after):
            bpy.app.timers.register(_after, first_interval=.05)
        return
    for o in L:
        settle(o)


def preview(o):
    """Pendant un geste qui tient des clés : le chemin suit, les clés ne sont ni ajoutées ni triées"""
    C = curves(o)
    if not (0 in C or 1 in C):
        return
    now = pack(o, read(o))
    was = _held.get(o.name, o[KEY])
    if len(now) == len(was) and np.array_equal(now, np.asarray(was, np.float64)):
        return
    _held[o.name], _busy[0] = now, True
    try:
        bake(o, C)
    finally:
        _busy[0] = False


def _after():
    """Le geste est fini : les chemins se règlent pour de bon"""
    if gesture():
        return .05
    _held.clear()
    for w in bpy.context.window_manager.windows:
        _watch(w.scene)


@bpy.app.handlers.persistent
def _saving(*_a):
    if not T():
        return
    for sc in bpy.data.scenes:
        for o in sc.objects:
            if o and KEY in o:
                preview(o) if gesture() else settle(o)


# ---------------------------------------------------------------- outils
def smooth(o, frames=None, C=None):
    """Bézier automatique d'After : chaque clé regarde ses deux voisines"""
    C = C or curves(o)
    F = model(o).F
    P = {f: np.array([key_at(C[i], f).co.y for i in (0, 1)]) for f in F}
    for n, f in enumerate(F):
        if frames is None or any(abs(f - g) < .02 for g in frames):
            a, b = F[max(0, n - 1)], F[min(len(F) - 1, n + 1)]
            v = (P[b] - P[a]) / 6 if 0 < n < len(F) - 1 else np.zeros(2)
            set_tangents(o, f, -v, v, C)


def chosen(o, C):
    return [k.co.x for k in (C.get(0) or C.get(1)).keyframe_points if any((q := key_at(fc, k.co.x)) and q.select_control_point for fc in C.values())]


def outline(c):
    """Premier tracé d'une forme : ([(point, entrante, sortante)], fermé), dans la compo"""
    m = c.matrix_world
    for s in c.data.splines:
        if s.type == "BEZIER" and len(s.bezier_points) > 1:
            return [tuple(m @ v for v in (b.co, b.handle_left, b.handle_right)) for b in s.bezier_points], s.use_cyclic_u
        if s.type == "POLY" and len(s.points) > 1:
            return [(m @ b.co.xyz,) * 3 for b in s.points], s.use_cyclic_u
    return None


def follow(o, path, f0, f1, constant=True):
    """Le calque suit un tracé : une clé par point, celles du milieu flottantes. Le tracé reste libre ensuite"""
    pts, closed = path
    if closed:
        pts = pts + [pts[0]]
    base = o.parent.matrix_world @ o.matrix_parent_inverse if o.parent else None
    back = (lambda v: base.inverted_safe() @ v) if base else (lambda v: v)
    if on(o):
        forget(o)
    if curves(o):
        from .courbes import _drop
        _drop(o, "location")
    z = o.location.z
    n = len(pts) - 1
    for i, (p, _a, _b) in enumerate(pts):
        q = back(p)
        o.location = q.x, q.y, z
        o.keyframe_insert("location", frame=f0 + (f1 - f0) * i / n)
    C = curves(o)
    for i, (p, a, b) in enumerate(pts):
        q, a, b = back(p), back(a), back(b)
        for c in (0, 1):
            k = C[c].keyframe_points[i]
            put(k, 0 if i == 0 else a[c] - q[c], 0 if i == n else b[c] - q[c])
        for fc in C.values():
            k = fc.keyframe_points[i]
            k.interpolation = "LINEAR"
            set_roving(k, constant and 0 < i < n)
    o[KEY] = [0.0]
    settle(o, True)


class AK_OT_traj(bpy.types.Operator):
    "Trajectoire de la position"
    bl_idname = "nemo_kit.trajectory"
    bl_label = "Trajectoire"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[
        ("ROVE", "Clés flottantes dans le temps", "Les clés choisies glissent dans le temps pour que la vitesse reste fluide entre leurs voisines fixes. Sans clé choisie : toutes celles du milieu"),
        ("FIX", "Refixer les clés flottantes", "Les clés gardent l'instant où elles se trouvent"),
        ("SMOOTH", "Trajectoire courbe automatique", "Arrondit le chemin aux clés choisies, sinon à toutes, sans toucher à la vitesse"),
        ("STRAIGHT", "Trajectoire en ligne droite", "Remet un angle aux clés choisies, sinon à toutes"),
        ("REVERSE", "Parcourir à l'envers", "Le calque part de la fin du chemin")], options={"HIDDEN"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        n = 0
        for o in [o for o in T().picked_layers(context) if not o.hide_select]:
            C = curves(o)
            if max((len(fc.keyframe_points) for fc in C.values()), default=0) < 2:
                continue
            adopt(o)
            C, n = curves(o), n + 1
            S = chosen(o, C)
            for fc in C.values() if self.do in ("ROVE", "FIX") else ():
                for k in fc.keyframe_points:
                    if not S or any(abs(k.co.x - f) < .02 for f in S):
                        set_roving(k, self.do == "ROVE")
                        if self.do == "FIX":
                            x = round(k.co.x) - k.co.x
                            k.handle_left.x, k.handle_right.x, k.co.x = k.handle_left.x + x, k.handle_right.x + x, k.co.x + x
            if self.do == "SMOOTH":
                smooth(o, S or None, C)
            elif self.do == "STRAIGHT":
                for f in S or model(o).F:
                    set_tangents(o, f, (0, 0), (0, 0), C)
            elif self.do == "REVERSE":
                turn(o, C)
            settle(o, True)
        if not n:
            self.report({"INFO"}, "Il faut un calque dont la position a au moins deux clés")
            return {"CANCELLED"}
        context.scene.frame_set(context.scene.frame_current)
        T().redraw()
        return {"FINISHED"}


def turn(o, C):
    """Mêmes instants, même allure, chemin inverse : valeurs et tangentes s'échangent d'un bout à l'autre"""
    grips = [(s.kind(), s.grip(1), s.grip(-1)) for s in Model(read(o), tuple(o.location)).segs]
    for fc in C.values():
        K = fc.keyframe_points
        for k, (y, a, b) in zip(K, [(k.co.y, *tangent(k)) for k in reversed(K)]):
            k.co.y = y
            if fc.array_index < 2:
                put(k, b, a)
    for s, (kind, a, b) in zip(Model(read(o), tuple(o.location)).segs, grips):
        for i in s.rows if kind == 2 else ():
            for f, h, (u, p), side in ((s.f0, "handle_right", a, 1), (s.f1, "handle_left", b, -1)):
                k = key_at(C[i], f)
                k.handle_left_type = k.handle_right_type = "FREE"
                setattr(k, h, (f + side * u * (s.f1 - s.f0), k.co.y + side * p * s.vec[i]))
    for fc in C.values():
        fc.update()


class AK_OT_follow(bpy.types.Operator):
    """Fait parcourir un tracé aux calques sélectionnés : choisir la forme (dessinée à la plume) et les calques à déplacer. Des clés se posent sur la Position, à vitesse constante, et se retouchent ensuite comme les autres"""
    bl_idname = "nemo_kit.follow_path"
    bl_label = "Suivre un tracé"
    bl_options = {"REGISTER", "UNDO"}
    seconds: FloatProperty(name="Durée (s)", default=2, min=.05, soft_max=30)
    constant: BoolProperty(name="Vitesse constante", default=True, description="Les clés du milieu flottent dans le temps")
    ease: BoolProperty(name="Départ et arrivée adoucis", default=False)
    orient: BoolProperty(name="Orienter le long du tracé", default=False)

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        L = [o for o in T().picked_layers(context) if not o.hide_select]
        shapes = [o for o in L if o.type == "CURVE" and outline(o)]
        act = context.object if context.object in shapes else shapes[0] if shapes else None
        movers = [o for o in L if o is not act and o.type != "CAMERA"]
        if not act or not movers:
            self.report({"INFO"}, "Sélectionner une forme dessinée à la plume et le calque qui doit la suivre")
            return {"CANCELLED"}
        path, f0 = outline(act), context.scene.frame_current
        fps = context.scene.render.fps / context.scene.render.fps_base
        for o in movers:
            follow(o, path, f0, f0 + max(1, round(self.seconds * fps)), self.constant)
            if self.ease:
                C = curves(o)
                for fc in C.values():
                    K = fc.keyframe_points
                    a, b, c, d = K[0], K[1], K[-2], K[-1]
                    a.interpolation = c.interpolation = "BEZIER"
                    for k in K:
                        k.handle_left_type = k.handle_right_type = "FREE"
                    a.handle_right, d.handle_left = (a.co.x + (b.co.x - a.co.x) * .3333, a.co.y), (d.co.x - (d.co.x - c.co.x) * .3333, d.co.y)
                    fc.update()
                settle(o, True)
            o.ak_orient = self.orient
        T().pick(context, movers)
        context.scene.frame_set(f0)
        T().redraw()
        return {"FINISHED"}


class AK_MT_traj(bpy.types.Menu):
    bl_label = "Trajectoire"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.follow_path", text="Suivre un tracé")
        l.separator()
        for do in ("ROVE", "FIX"):
            l.operator("nemo_kit.trajectory", text=bpy.ops.nemo_kit.trajectory.get_rna_type().properties["do"].enum_items[do].name).do = do
        l.separator()
        for do in ("SMOOTH", "STRAIGHT", "REVERSE"):
            l.operator("nemo_kit.trajectory", text=bpy.ops.nemo_kit.trajectory.get_rna_type().properties["do"].enum_items[do].name).do = do


classes = (AK_OT_traj, AK_OT_follow, AK_MT_traj)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.depsgraph_update_post.append(_watch)
    bpy.app.handlers.save_pre.append(_saving)


def unregister():
    if bpy.app.timers.is_registered(_after):
        bpy.app.timers.unregister(_after)
    for h, f in ((bpy.app.handlers.depsgraph_update_post, _watch), (bpy.app.handlers.save_pre, _saving)):
        if f in h:
            h.remove(f)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
