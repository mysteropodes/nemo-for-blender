"""Les points du tracé qu'on modifie à la souris : lesquels sont choisis, où ils sont à l'écran, et ce qu'il y a sous le curseur"""
import numpy as np
from . import pen_points
from .comp import PX
from .lignes_prises import look, unit
from .traits_points import project

sel = {"o": "", "pts": set()}                           # le calque ouvert, et ses points choisis : (tracé, point)
state = {"hot": None, "box": None}                      # ce que le geste prendrait, et le rectangle en cours
FINE = 24                                               # morceaux de droite pour dessiner une courbe
_t = np.linspace(0, 1, FINE + 1)[None, :, None]


def able(o):
    return o is not None and o.type == "CURVE" and bool(o.get("ak_calque")) and "ak_roto" not in o and not o.hide_select and any(sp.type == "BEZIER" for sp in o.data.splines)


def shape(context):
    """Le calque dont les points sont ouverts, s'il est encore là, choisi et libre"""
    o = context.object
    return o if o is not None and o.name == sel["o"] and context.mode == "OBJECT" and o.select_get() and able(o) else None


def kept(paths):
    """Les points choisis qui existent encore : une annulation a pu en enlever"""
    sel["pts"] = {(s, i) for s, i in sel["pts"] if s < len(paths) and i < len(paths[s]["pts"])}
    return sel["pts"]


def forget():
    sel.update(o="", pts=set())
    state.update(hot=None, box=None)


# ---------------------------------------------------------------- à l'écran
def _flat(context, o, P):
    """Points du calque, dans un tableau de n'importe quelle forme → écran, pliés par Shapper s'il y est"""
    return project(context, o, look(o, P.reshape(-1, 2) * PX)).reshape(P.shape)


def spots(context, o, paths):
    """Pour chaque tracé : un tableau (points, 3, 2), chaque point et ses deux poignées"""
    return [_flat(context, o, np.array([[v[:2] for v in p[:3]] for p in q["pts"]], float).reshape(-1, 3, 2)) for q in paths]


def curves(context, o, paths):
    """Pour chaque tracé : un tableau (segments, FINE + 1, 2)"""
    out = []
    for q in paths:
        P, S = np.array([[v[:2] for v in p[:3]] for p in q["pts"]], float).reshape(-1, 3, 2), pen_points.segments(q)
        a, b = ([x[n] for x in S] for n in (0, 1))
        A, B, C, D = (v[:, None] for v in (P[a, 0], P[a, 2], P[b, 1], P[b, 0]))
        out.append(_flat(context, o, (1 - _t) ** 3 * A + 3 * (1 - _t) ** 2 * _t * B + 3 * (1 - _t) * _t ** 2 * C + _t ** 3 * D))
    return out


def grips(paths, spot):
    """Les poignées qui se voient, celles des points choisis : [(tracé, point, côté, place)]"""
    return [(s, i, c, spot[s][i, c]) for s, i in sorted(kept(paths)) for c in (2, 1) if pen_points.drawn(paths[s], i, paths[s]["pts"][i][c])]


def hit(context, o, x, y):
    """(geste, tracé, point, côté) : GRIP une poignée, PT un point, SEG le tracé, ou None"""
    m, paths = np.array([x, y], float), pen_points.shown(o)
    spot = spots(context, o, paths)
    for s, i, c, p in grips(paths, spot):
        if np.linalg.norm(p - m) < unit(8):
            return "GRIP", s, i, c
    best = None
    for s, S in enumerate(spot):
        d = np.linalg.norm(S[:, 0] - m, axis=1)
        i = int(np.argmin(d)) if len(d) else 0
        if len(d) and d[i] < unit(9) and (best is None or d[i] < best[0]):
            best = d[i], "PT", s, i, 0
    if best is None:
        for s, S in enumerate(curves(context, o, paths)):
            if not len(S):
                continue
            A, E = S[:, :-1], S[:, 1:] - S[:, :-1]
            f = np.clip(((m - A) * E).sum(2) / np.maximum((E * E).sum(2), 1e-9), 0, 1)
            d = np.linalg.norm(A + E * f[..., None] - m, axis=2).min(1)
            i = int(np.argmin(d))
            if d[i] < unit(6) and (best is None or d[i] < best[0]):
                best = d[i], "SEG", s, i, 0
    return best and best[1:]


def ends(o, s, i):
    """Les deux bouts du segment i du tracé s"""
    return {(s, k) for k in pen_points.segments(pen_points.read(o.data)[s])[i]}


def inside(context, o, x, y):
    """La souris est-elle dans l'encombrement du tracé, à une marge près ?"""
    P = np.concatenate([S.reshape(-1, 2) for S in curves(context, o, pen_points.shown(o))] or [np.zeros((0, 2))])
    g = unit(12)
    return bool(len(P)) and bool(((P.min(0) - g <= (x, y)) & (P.max(0) + g >= (x, y))).all())


def boxed(context, o, box):
    """Les points que le rectangle contient"""
    a, b = np.minimum(box[:2], box[2:]), np.maximum(box[:2], box[2:])
    return {(s, int(i)) for s, S in enumerate(spots(context, o, pen_points.shown(o))) for i in np.flatnonzero(((S[:, 0] >= a) & (S[:, 0] <= b)).all(1))}
