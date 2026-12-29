"""Le point de vue sur un décor en perspective, en nombres : plongée, contre-plongée, trois quarts, cadre penché. L'œil tourne autour d'un point du décor, le décor ne change pas."""
import math
from collections import namedtuple
import numpy as np
from . import perspective as calcul

BAS, HAUT = -60, 75                                     # degrés : de la contre-plongée à la vue d'en haut
COTES = 14, 76                                          # plus loin, un des deux murs se verrait par la tranche
PENCHE = 45
RAS = 15                                                # en contre-plongée de tant de degrés, l'œil est presque au sol
PLAT = .3                                               # en dessous, les verticales sont droites
# autour de quoi l'œil tourne : (x, z) depuis le point d'attache ; hauteur de l'œil à plat ; distance à plat, et en plongée ; ce que l'œil avait en plus au départ, à la plongée la ;
# centre de la vue au départ ; entre quelles hauteurs de l'image reste le pied du décor
Pivot = namedtuple("Pivot", "x z h r loin ecart la px py y0 y1")


def angles(D):
    """(plongée, tour, penché) en degrés, ou rien. Plongée : positive quand l'œil regarde vers le bas"""
    C = calcul.camera(D)
    if C is None:
        return None
    A = C[2]
    return np.degrees((math.atan2(A[1, 2], math.hypot(*A[1, :2])), math.atan2(A[2, 2], A[0, 2]), math.atan2(-A[1, 0], A[1, 1])))


def _place(q, plongee, tour):
    """(où est le pivot sur le sol, vu de l'œil ; hauteur de l'œil) : il monte pour plonger, il descend près du sol pour regarder vers le haut"""
    p, t = math.radians(plongee), math.radians(tour)
    r = q.r + (q.loin - q.r) * min(1, max(0, plongee) / 30)
    y = q.h + r * math.sin(p) if plongee > 0 else q.h * (1 - .8 * min(1, -plongee / RAS))
    if plongee * q.la > 0:
        y += q.ecart * min(1, plongee / q.la)
    return r * math.cos(p) * np.array((math.cos(t), math.sin(t))), y


def _recadre(D, q):
    """De combien l'image glisse en hauteur pour que le pied du décor y reste"""
    C = calcul.camera(D)
    s = calcul.lieu(C, D.attache())
    y = 0 if s is None else s[1] - C[0][1] + q.py
    return 0 if s is None else min(max(y, q.y0), q.y1) - y


def pivot(D, garde=None):
    """Le pivot de ce décor. garde : celui d'avant, s'il va encore avec lui"""
    C = calcul.camera(D)
    p, t, _r = angles(D)
    ici, y = D.attache()[[0, 2]], D.haut[1]
    if garde is not None and garde[3] > 0:
        q = Pivot(*garde)
        a, h = _place(q, p, t)
        if np.linalg.norm(ici + (q.x, q.z) - a) < .02 * q.r and abs(h - y) < .05 * y and np.linalg.norm(C[0] - (q.px, q.py + _recadre(D, q))) < 1:
            return q
    s = calcul.lieu(C, D.attache())
    s = D.h / 2 if s is None else s[1]
    r = float(np.linalg.norm(ici))
    r = r if D.dehors else min(.8 * r, 6 * D.metre)     # devant un immeuble, l'œil recule pour le voir d'en haut
    q = Pivot(0, 0, y if abs(p) <= PLAT else 1.6 * D.metre, r, max(r, 2.4 * (y - D.bas[1])) if D.dehors else r, 0, p, *C[0], min((.74 if D.dehors else .12) * D.h, s), max(.9 * D.h, s))
    a, h = _place(q, p, t)
    return q._replace(x=a[0] - ici[0], z=a[1] - ici[1], ecart=y - h)


def regarde(D, plongee, tour, penche, q):
    """Le même décor vu d'ailleurs → un nouveau décor, ou None. q : ce que donne pivot()"""
    C, N = calcul.camera(D), D.copie()
    if C is None:
        return None
    P, f = np.array((q.px, q.py)), C[1]
    plongee, penche = min(HAUT, max(BAS, plongee)), min(PENCHE, max(-PENCHE, penche))
    tour = 90 if D.n == 1 else min(COTES[1], max(COTES[0], tour))
    if D.n > 1:                                         # à plat et sans pencher deux fuites suffisent, si elles disent bien ce centre-là
        c = np.array((D.w, D.h)) / 2 - P
        o = np.array((math.cos(math.radians(penche)), math.sin(math.radians(penche))))
        droit = abs(plongee) < PLAT and np.linalg.norm(o * float(c @ o)) < .5 and 21 < tour < 69
        N.n = 2 if droit else 3
        plongee = 0 if droit else math.copysign(max(PLAT, abs(plongee)), plongee)
    A = calcul.tourne(plongee, tour, penche, D.n == 1)
    if D.n == 1:
        N.pose = np.array((plongee, penche))
        N.V[:] = P + f * A[2, :2] / A[2, 2]
    else:
        for i, k in enumerate((0, 2, 1)[:N.n]):
            N.V[i] = P + f * A[k, :2] / A[k, 2]
    a, y = _place(q, plongee, tour)
    if abs(y - (D.haut[1] - D.bas[1])) < .1:            # pile à la hauteur du plafond, il ne se verrait que par la tranche
        y += .2
    a = a - (q.x, q.z) - D.attache()[[0, 2]]            # de combien le décor glisse sous l'œil
    d = np.array((a[0], y - D.haut[1], a[1]))
    N.bas, N.haut, N.oeil = D.bas + d, D.haut + d, y / D.metre
    if calcul.camera(N) is None:
        return None
    N.V[:, 1] += _recadre(N, q)
    return N
