"""Où sont, à l'écran, les objets d'une scène 3D et les calques d'une compo, pour couper la scène en moins d'images (tranches_3d.py)."""
import numpy as np
try:
    from . import moteur
except ImportError:                                     # lancé par un script, hors d'un paquet
    import moteur

ARETES = np.array([(a, a | b) for b in (1, 2, 4) for a in range(8) if not a & b])
COINS = np.array([(i & 1, i >> 1 & 1, i >> 2 & 1) for i in range(8)], np.float64)
MARGE = 4                                               # points : la largeur d'un bord adouci, et de quoi être sûr
RIEN = np.array([np.inf, np.inf, -np.inf, -np.inf])
TOUT = -RIEN


def boites(depsgraph):
    """Les huit coins, dans la scène, de chaque objet 3D que voit la caméra → (objets, 8, 3). Les calques du kit, qui ne sont là que pour leur ombre, n'en sont pas"""
    out = []
    for q in depsgraph.object_instances:
        o = q.object
        if q.is_instance and o.type not in ("LIGHT", "EMPTY") and o.visible_camera:
            b, M = np.array(o.bound_box), np.array(q.matrix_world)
            b = b.min(0) + COINS * np.ptp(b, 0)
            out.append(b @ M[:3, :3].T + M[:3, 3])
    return np.array(out).reshape(-1, 8, 3)


def a_l_ecran(boites, projette, bas, haut, taille):
    """Le rectangle (x0, y0, x1, y1), en points et depuis le haut, de ce que montrent ces objets entre deux hauteurs"""
    pris = [np.zeros((0, 3))]
    for b in boites[(boites[:, :, 2].min(1) <= haut) & (boites[:, :, 2].max(1) >= bas)]:
        pris.append(b[(b[:, 2] >= bas) & (b[:, 2] <= haut)])
        p, q = b[ARETES[:, 0]], b[ARETES[:, 1]]
        for z in (bas, haut):                           # là où ses arêtes passent la hauteur
            d = q[:, 2] - p[:, 2]
            v = (p[:, 2] - z) * (q[:, 2] - z) < 0
            pris.append(p[v] + (q - p)[v] * ((z - p[v, 2]) / d[v])[:, None])
    p = np.concatenate(pris)
    if not len(p):
        return RIEN
    p = np.concatenate([p, np.ones((len(p), 1))], 1) @ projette.T
    if p[:, 3].min() <= 1e-6:                           # il touche l'œil
        return TOUT
    x, y = (p[:, 0] / p[:, 3] + 1) / 2 * taille[0], (1 - p[:, 1] / p[:, 3]) / 2 * taille[1]
    return np.array([x.min() - MARGE, y.min() - MARGE, x.max() + MARGE, y.max() + MARGE])


def des_calques(cadre, calques):
    """Le rectangle à l'écran de chaque calque donné au moteur → (calques, 4). cadre(forme) → le sien, dans son repère, ou None"""
    M = calques["matrice"].astype(np.float64)
    b = np.array([cadre(n) or TOUT for n in calques["forme"].tolist()], np.float64).reshape(-1, 4)
    r = np.where((calques["genre"] != moteur.PHOTO) & (calques["genre"] != moteur.PLEIN), calques["rayon"], 0).astype(np.float64)
    sur = np.isfinite(b).all(1) & (calques["genre"] != moteur.PHOTO)               # une photo floue déborde de sa forme d'un écart compté en points de la photo
    b = np.where(sur[:, None], b, 0) + r[:, None] * (-4, -4, 4, 4)
    x, y = b[:, [0, 2, 0, 2]], b[:, [1, 1, 3, 3]]
    X, Y = M[:, :1] * x + M[:, 2:3] * y + M[:, 4:5], M[:, 1:2] * x + M[:, 3:4] * y + M[:, 5:6]
    out = np.stack([X.min(1), Y.min(1), X.max(1), Y.max(1)], 1) + (-MARGE, -MARGE, MARGE, MARGE)
    out[~sur] = TOUT
    out[(calques["genre"] == moteur.OUVRE) | (calques["genre"] == moteur.FERME)] = RIEN       # un groupe ne montre que ses calques
    return out


def se_touchent(a, b):
    """Un de ces rectangles touche-t-il l'autre ?"""
    return bool(((a[..., 0] < b[2]) & (a[..., 2] > b[0]) & (a[..., 1] < b[3]) & (a[..., 3] > b[1])).any())
