"""Ce que partagent les outils de l'onglet « Outils » : le volet, les calques choisis, des courbes de Bézier simples tirées de valeurs image par image."""
import bpy
import numpy as np
from mathutils import Vector
from . import exprs, panes, pivot, precomp, units
from .comp import PX
from .units import T, in_comp


class Pane:
    """Un outil de l'onglet « Outils ». C'est workshop.py qui l'affiche, replié ou déplié"""
    bl_label = ""
    layout = None


class Op:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def no(self, text):
        """Rien à faire : on dit quoi choisir, et rien ne change"""
        self.report({"INFO"}, text)
        return {"CANCELLED"}


def fps(s):
    return s.render.fps / s.render.fps_base


def picked(context, folders=False):
    """Les calques choisis, du haut vers le bas de la timeline, sans la caméra ni ceux qui sont verrouillés"""
    from .folders import ordered
    return [o for o in ordered(context.scene) if o.select_get() and not o.hide_select and o.type not in {"CAMERA", "LIGHT"} and "ak_dessous" not in o and (folders or not precomp.is_ctl(o))]


def center(o):
    """Le milieu du calque dans la compo, en unités"""
    if o.type == "EMPTY" and not precomp.is_ctl(o):
        return o.matrix_world.translation.copy()
    B = [o.matrix_world @ c for c in units.box(o)]
    return Vector((min(p.x for p in B) + max(p.x for p in B), min(p.y for p in B) + max(p.y for p in B), 0)) / 2


def size(o):
    """Largeur et hauteur du calque dans la compo, en unités"""
    if o.type == "EMPTY" and not precomp.is_ctl(o):
        return 0.0, 0.0
    B = [o.matrix_world @ c for c in units.box(o)]
    return max(p.x for p in B) - min(p.x for p in B), max(p.y for p in B) - min(p.y for p in B)


def shift(o, d):
    """Déplace le calque de d, donné dans la compo, avec toutes ses clés de position"""
    if o.parent:
        d = (o.parent.matrix_world @ o.matrix_parent_inverse).to_3x3().inverted_safe() @ Vector((d[0], d[1], 0))
    pivot._offset(o, Vector((d[0], d[1], 0)))


def field(o, path):
    """Une propriété qu'on peut lire et changer image par image, sans expression par-dessus"""
    return not exprs.on(o, path)


# ---------------------------------------------------------------- des valeurs aux clés
def _bend(X, V, a, b, hard):
    """Pentes aux deux bouts d'un tronçon : d'un seul côté à un choc ou à un bout, des deux côtés ailleurs"""
    def slope(i, side):
        lo, hi = (i, i + 1) if side > 0 else (i - 1, i)
        if i not in hard and 0 < i < len(X) - 1:
            lo, hi = i - 1, i + 1
        elif b - a >= 3:                                # quatre points : la vraie pente à l'instant du choc ou de l'arrêt
            j = [i + n * side for n in range(4)]
            if abs((X[j[3]] - X[i]) - 3 * (X[j[1]] - X[i])) < 1e-6:
                return (-11 * V[i] + 18 * V[j[1]] - 9 * V[j[2]] + 2 * V[j[3]]) / (6 * (X[j[1]] - X[i]))
        elif b - a >= 2:                                # parabole par trois points : la vraie pente à l'instant du choc
            j, k = i + side, i + 2 * side
            h = X[j] - X[i]
            return (4 * V[j] - 3 * V[i] - V[k]) / (2 * h) if abs((X[k] - X[i]) - 2 * h) < 1e-6 else (V[j] - V[i]) / h
        return (V[hi] - V[lo]) / (X[hi] - X[lo])
    return slope(a, 1), slope(b, -1)


_TT = np.linspace(0, 1, 49)
_B = np.stack(((1 - _TT) ** 3, 3 * _TT * (1 - _TT) ** 2, 3 * _TT ** 2 * (1 - _TT), _TT ** 3))
_PAIRS = [(a, b) for a in (1 / 3, .42, .25, .55, .15, .7) for b in (1 / 3, .42, .25, .55, .15, .7) if a + b <= 1]


def _one(X, V, a, b, hard, tol):
    """(longueur de la poignée de départ, de celle d'arrivée, pentes) d'une seule courbe entre a et b qui reste à moins de tol, ou None"""
    m0, m1 = _bend(X, V, a, b, hard)
    if b - a < 2:
        return 1 / 3, 1 / 3, m0, m1
    w, x, y = X[b] - X[a], (X[a:b + 1] - X[a]) / (X[b] - X[a]), V[a:b + 1]
    ends = [(m0, m1)] + [(0.0 if a in hard else m0, 0.0 if b in hard else m1)] * (a in hard or b in hard)     # une clé lissée : pente nulle
    for m0, m1 in ends:
        for l0, l1 in _PAIRS:
            Y = _B[0] * y[0] + _B[1] * (y[0] + m0 * w * l0) + _B[2] * (y[-1] - m1 * w * l1) + _B[3] * y[-1]
            if np.abs(np.interp(x, _B[1] * l0 + _B[2] * (1 - l1) + _B[3], Y) - y).max() <= tol:
                return l0, l1, m0, m1
    return None


def fit(X, V, tol, hard=()):
    """Le moins de clés possible pour rester à moins de tol des valeurs. hard : rangs des chocs, où la courbe a le droit de casser.
    Rend [(x, valeur, pente d'arrivée, pente de départ, écart à gauche, écart à droite)] ; une poignée fait un tiers de l'écart"""
    X, V = np.asarray(X, float), np.asarray(V, float)
    n = len(X) - 1
    hard = {0, n, *hard}
    if n < 1 or np.ptp(V) <= tol:
        return [(X[0], float(V[0]), 0.0, 0.0, 1.0, 1.0)]
    H, S = sorted(hard), []
    for u, v in zip(H, H[1:]):
        a = u
        while a < v:                                    # le tronçon le plus long qui tient, cherché en doublant puis en coupant en deux
            good, step, bad = (a + 1, _one(X, V, a, a + 1, hard, tol)), 2, v + 1
            r = _one(X, V, a, v, hard, tol)
            if r:
                good = (v, r)
            while not r and a + step < bad:
                q = _one(X, V, a, a + step, hard, tol)
                if q:
                    good, step = (a + step, q), step * 2
                else:
                    bad = a + step
            while not r and bad - good[0] > 1:
                m = (bad + good[0]) // 2
                q = _one(X, V, a, min(m, v), hard, tol)
                good, bad = ((m, q), bad) if q and m <= v else (good, m)
            S.append((a, *good))
            a = good[0]
    out = [[X[a], float(V[a]), 0.0, 0.0, 1.0, 1.0] for a, _b, _r in S] + [[X[n], float(V[n]), 0.0, 0.0, 1.0, 1.0]]
    for i, (a, b, (l0, l1, m0, m1)) in enumerate(S):
        w = 3 * (X[b] - X[a])
        out[i][3], out[i][5], out[i + 1][2], out[i + 1][4] = m0, l0 * w, m1, l1 * w
    return [tuple(k) for k in out]


def breaks(V, tol):
    """Rangs où la vitesse change d'un coup : chocs, arrêts nets, débuts de pause"""
    V = np.asarray(V, float)
    if len(V) < 5:
        return ()
    d = np.diff(V)
    a = np.abs(np.diff(d))                              # a[i] : cassure au rang i + 1
    out = []
    for i in range(len(a)):
        around = max(a[i - 1] if i else 0, a[i + 1] if i + 1 < len(a) else 0)
        if a[i] > 4 * tol and a[i] > 3 * around:
            out.append(i + 1)
    return out


def write(o, path, i, K, span=None):
    """Pose les clés rendues par fit, à la place de celles qui étaient dans span (par défaut, de la première à la dernière)"""
    v = o.path_resolve(path)
    many = hasattr(v, "__len__")
    o.keyframe_insert(path, index=i if many else -1, frame=K[0][0])
    fc = next(c for c in T().curves_for(o, path) if not many or c.array_index == i)
    put(fc, K, span)
    return fc


def put(fc, K, span=None):
    P = fc.keyframe_points
    a, b = span or (K[0][0], K[-1][0])
    for n in reversed(range(len(P))):
        if a - .01 <= P[n].co.x <= b + .01:
            P.remove(P[n], fast=True)
    for k in K:
        P.insert(k[0], k[1], options={"FAST"})
    P.sort()
    D = {round(k[0], 2): k for k in K}
    for q in P:
        k = D.get(round(q.co.x, 2))
        if k:
            q.interpolation, q.handle_left_type, q.handle_right_type = "BEZIER", "FREE", "FREE"
            q.handle_left, q.handle_right = (k[0] - k[4] / 3, k[1] - k[2] * k[4] / 3), (k[0] + k[5] / 3, k[1] + k[3] * k[5] / 3)
    fc.update()


def redraw():
    if T():
        T().redraw()


def big(l, op, text, icon="NONE", **args):
    """Le bouton principal d'un volet"""
    r = l.row()
    r.scale_y = 1.25
    b = r.operator(op, text=text, icon=icon)
    for k, v in args.items():
        setattr(b, k, v)
    return b


def split(l, on=True):
    c = l.column(align=True)
    c.use_property_split, c.use_property_decorate = on, False
    return c


PXU = PX


def register():
    pass


def unregister():
    pass
