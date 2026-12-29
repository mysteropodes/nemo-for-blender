"""Le contour progressif à largeur variable d'un masque : ce que vaut la largeur à chaque point de son bord. Mêmes règles que `plume_masque.py` du kit."""
import numpy as np
try:
    from . import refus
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus

SERRE, DOUCEUR = 512, 12                                # points le long du tracé, et passes d'adoucissement de la largeur
COTES = 96                                              # un côté long se coupe : la largeur change en chemin


def _trace(sp, pas=24):
    """Un tracé de Blender en petits pas → (points, largeurs)"""
    B = sp.bezier_points
    ici = [(np.array(p.co)[:2], np.array(p.handle_left)[:2], np.array(p.handle_right)[:2], p.tilt / refus.kit("plume_masque").WAY / refus.kit("comp").PX) for p in B]
    P, W, t = [], [], (np.arange(pas) / pas)[:, None]
    for n in range(len(ici) if sp.use_cyclic_u else len(ici) - 1):
        (a, _g, b, u), (d, c, _d, v) = ici[n], ici[(n + 1) % len(ici)]
        P.append(a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3)
        W.append(u + (v - u) * t[:, 0])
    return np.concatenate(P), np.concatenate(W)


def _egal(P, W):
    """Des points à égale distance, et des largeurs qui passent en douceur de l'une à l'autre"""
    P, W = np.concatenate([P, P[:1]]), np.append(W, W[0])
    l = np.append(0, np.cumsum(np.hypot(*np.diff(P, axis=0).T)))
    x = np.arange(SERRE) / SERRE * l[-1]
    W = np.interp(x, l, W)
    for _i in range(DOUCEUR):
        W = (np.roll(W, 1) + W + np.roll(W, -1)) / 3
    return np.stack([np.interp(x, l, P[:, 0]), np.interp(x, l, P[:, 1])], 1), W


def garnit(o, q):
    """→ (tailles, points, règle, largeurs) de ce morceau"""
    if o.type != "CURVE" or any(sp.type != "BEZIER" for sp in o.data.splines):
        L = []
    else:
        L = [_egal(*_trace(sp)) for sp in o.data.splines if len(sp.bezier_points) > 1 and any(p.tilt for p in sp.bezier_points)]
        L += [_egal(*_trace(sp)) for sp in o.data.splines if L and len(sp.bezier_points) > 1 and not any(p.tilt for p in sp.bezier_points)]
    if not L:                                           # la même largeur partout
        return q.tailles, q.points, q.regle, np.zeros(len(q.points), np.float32)
    x0, y0, x1, y1 = q.cadre
    pas, points, tailles, i = max(x1 - x0 + y1 - y0, 1e-6) * 2 / COTES, [], [], 0
    for n in q.tailles.tolist():
        p = q.points[i:i + n].astype(float)
        i += n
        d = np.roll(p, -1, 0) - p
        fois = np.maximum(1, np.ceil(np.hypot(*d.T) / pas)).astype(int)
        rang = np.arange(fois.sum()) - np.repeat(np.cumsum(fois) - fois, fois)
        points.append(np.repeat(p, fois, 0) + np.repeat(d, fois, 0) * (rang / np.repeat(fois, fois))[:, None])
        tailles.append(int(fois.sum()))
    points = np.concatenate(points)
    P, W = np.concatenate([p for p, _w in L]), np.concatenate([w for _p, w in L])
    pres = np.concatenate([((c[:, None] - P[None]) ** 2).sum(2).argmin(1) for c in np.array_split(points, max(1, len(points) // 500))])
    return np.array(tailles, np.uint32), points.astype(np.float32), q.regle, W[pres].astype(np.float32)
