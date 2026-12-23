"""Les points des traits d'un dessin : où ils sont, et à l'écran"""
import numpy as np
from .comp import PX

bell = lambda d: np.where(d < 1, .5 + .5 * np.cos(np.pi * np.minimum(d, 1)), 0.0)


def places(dr):
    v = np.empty(len(dr.attributes["position"].data) * 3, np.float32)
    dr.attributes["position"].data.foreach_get("vector", v)
    return v.reshape(-1, 3)


def ranges(dr):
    """Début et fin de chaque trait dans la liste des points"""
    n = np.cumsum([0, *(len(s.points) for s in dr.strokes)])
    return list(zip(n[:-1], n[1:]))


# ---------------------------------------------------------------- à l'écran
def project(context, o, P):
    """Points du calque (pixels) → écran"""
    r = context.region
    m = np.array(context.region_data.perspective_matrix @ o.matrix_world)
    P = np.asarray(P, float).reshape(-1, 2) / PX
    v = P @ m[:, :2].T + m[:, 3]
    w = np.where(np.abs(v[:, 3]) < 1e-9, 1e-9, v[:, 3])
    return np.stack(((v[:, 0] / w + 1) * r.width / 2, (v[:, 1] / w + 1) * r.height / 2), 1)
