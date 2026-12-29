"""Un calque penché, ou vu de biais par une caméra en perspective. Le moteur ne sait que tourner, étirer et incliner : ce qui fuit vers l'horizon se prépare ici.
Une forme nette se projette point par point ; sa matière se calcule directement à sa place à l'écran. Un calque plus compliqué (flou, ombre, masque) se dessine d'abord à plat, dans son plan, puis l'image se pose de biais."""
import math
import numpy as np
from . import refus_2d as refus
from .moteur_2d import LARGE, PLEIN

DROIT = 1e-6                                            # ce que l'éloignement peut varier, d'un point à l'autre, sans que cela se voie
GRAND = 4096                                            # côté, au plus, d'un calque dessiné à plat
FINE = 4
POSE = "fn recette(e: Endroit) -> vec4<f32> {\n    return lis(0u, e.uv, 0u, false);\n}\n"
COINS = np.array([(0, 0), (1, 0), (0, 1), (0, 1), (1, 0), (1, 1)], float)


def biais(E):
    """Quelles places ne se disent pas par une simple matrice ? E : du plan de chacune à l'écran (n, 3, 3)"""
    return np.abs(E[:, 2, :2]).max(1) > DROIT * np.maximum(np.abs(E[:, 2, 2]), 1e-9)


def ou(H, p):
    """Ces points du plan, vus de la caméra : (x·w, y·w, w)"""
    return p @ H[:, :2].T + H[:, 2]


def projette(H, tailles, points, pres):
    """Les contours d'une forme à l'écran, coupés à ce que la caméra peut voir → (tailles, points)"""
    q = ou(H, np.asarray(points, float))
    if (q[:, 2] >= pres).all():
        return tailles, (q[:, :2] / q[:, 2:]).astype(np.float32)
    T, L, a = [], [], 0
    for n in tailles.tolist():
        c, a = q[a:a + n], a + n
        d, dedans = np.roll(c, -1, 0), c[:, 2] >= pres
        out = []
        for u, v, x in zip(c, d, dedans):
            if x:
                out.append(u)
            if x != (v[2] >= pres):
                out.append(u + (v - u) * ((pres - u[2]) / (v[2] - u[2])))
        if len(out) > 2:
            T.append(len(out))
            L += out
    if not T:
        return np.zeros(0, np.uint32), np.zeros((0, 2), np.float32)
    L = np.array(L)
    return np.array(T, np.uint32), (L[:, :2] / L[:, 2:]).astype(np.float32)


class Vue:
    """La part d'écran que couvre une forme projetée : là se calcule sa matière"""

    def __init__(self, compo, H, points, pres):
        bas, haut = np.maximum(np.floor(points.min(0)) - 1, 0), np.minimum(np.ceil(points.max(0)) + 1, (compo.largeur, compo.hauteur))
        self.H, self.pres, self.vide = H, pres, bool((haut <= bas).any())
        self.bas, self.taille = bas, tuple(int(v) for v in np.maximum(haut - bas, 1))
        self.matrice = (1, 0, 0, 1, *bas.tolist())

    def pose(self, sommets):
        """Les mêmes sommets, à leur place à l'écran"""
        S = sommets.copy()
        q = ou(self.H, S[:, 6:8].astype(float))
        S[:, 0:2], S[:, 20], S[:, 21] = q[:, :2] - self.bas * q[:, 2:], q[:, 2], q[:, 2] - self.pres
        return S

    def finesse(self, sommets, taille):
        """Combien de lectures par point, par côté, pour ne rien sauter d'une image de cette taille"""
        q = self.pose(sommets)
        q = q[:, :2] / np.maximum(q[:, 20:21], self.pres)

        def aire(p):
            a, b = p[1::3] - p[0::3], p[2::3] - p[0::3]
            return np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum()
        with np.errstate(all="ignore"):
            return int(min(FINE, max(1, math.ceil((aire(sommets[:, 2:4] * taille) / max(aire(q), 1e-3)) ** .5))))


def carre(boite):
    """Les sommets d'un rectangle du plan, l'image droite dessus"""
    x0, y0, x1, y1 = boite
    S = np.zeros((6, LARGE), np.float32)
    S[:, 2:4] = S[:, 4:6] = COINS
    S[:, 6:8] = COINS * (x1 - x0, y1 - y0) + (x0, y0)
    S[:, 20] = 1
    return S


def penche(compo, o, rangs, E, K):
    """Les lignes de ce calque, prêtes pour le moteur. rangs : les siennes ; E : du plan de chaque place à l'écran ; K : au monde"""
    L, moi = [compo._lignes[i] for i in rangs], compo.place(o, o)
    formes = {q.numero: q for q in compo.formes_de(o)}
    simple = all(x.genre == PLEIN and x.qui == moi and x.forme in formes and (not x.peinture or compo.peints[x.peinture][0].calcul(compo.peints[x.peinture][1])) for x in L)
    H = E[moi]
    if not simple:
        return _a_plat(compo, o, rangs, L, H, K, moi)
    out = []
    for i, x in zip(rangs, L):
        q = formes[x.forme]
        tailles, points = projette(H, q.tailles, q.points, compo.pres)
        if not len(tailles):
            continue
        v = Vue(compo, H, points, compo.pres)
        if v.vide:
            continue
        r = compo.tout[i:i + 1].copy()
        r["matrice"], r["forme"] = (1, 0, 0, 1, 0, 0), _envoie(compo, ("biais", o.session_uid, x.forme), tailles, points, q.regle)
        if x.peinture:
            habit, clarte = compo.peints[x.peinture]
            n = compo._numero(("biais", x.peinture))
            cle, etapes = habit.calcul(clarte).etapes(compo, n, v)
            compo.attends(n, (cle, H.tobytes(), v.matrice), etapes)
            r["peinture"] = n
        out.append(r)
    return np.concatenate(out) if out else compo.tout[:0]


def _envoie(compo, cle, tailles, points, regle=0):
    n = compo._numero(cle)
    compo.attends(n, (tailles.tobytes(), points.tobytes()), ("forme", tailles, points, regle))
    return n


def _echelle(H, boite, pres):
    """Points de l'écran pour une unité du plan, là où il est le plus près"""
    x0, y0, x1, y1 = boite
    g = np.stack(np.meshgrid(np.linspace(x0, x1, 5), np.linspace(y0, y1, 5)), -1).reshape(-1, 2)
    q = ou(H, g)
    w = np.maximum(q[:, 2:], pres)
    p = q[:, :2] / w
    J = (H[None, :2, :2] - p[:, :, None] * H[None, 2:, :2]) / w[:, :, None]
    return float(np.linalg.norm(J, axis=(1, 2)).max() / 2 ** .5)


def _a_plat(compo, o, rangs, L, H, K, moi):
    x0, y0, x1, y1 = compo.formes_de(o)[0].cadre
    marge = max([0.0, *(4 * x.rayon() + (float(np.abs(x.decale()).max()) if x.decale else 0) for x in L if x.rayon)]) + .02
    boite = x0 - marge, y0 - marge, x1 + marge, y1 + marge
    l, h = boite[2] - boite[0], boite[3] - boite[1]
    s = min(max(_echelle(H, boite, compo.pres), 1.0), GRAND / max(l, h))
    w, k = max(8, math.ceil(l * s)), max(8, math.ceil(h * s))
    S = np.array([[w / l, 0, -boite[0] * w / l], [0, -k / h, boite[3] * k / h], [0, 0, 1]])
    R = compo.tout[rangs].copy()
    for q in compo.images_de({x.peinture for x in L if x.peinture}):
        compo.prepare(q, s)
    for r, x in zip(R, L):
        if x.qui is None:                               # le rectangle qui couvre tout : ici, tout le plan dessiné
            M = np.diag((w / compo.largeur, k / compo.hauteur, 1))
        elif x.qui == moi:
            M = S.copy()
        else:
            M = S @ np.linalg.lstsq(K[moi], K[x.qui], rcond=None)[0]
        if x.decale:
            M[:, 2] += M[:, :2] @ x.decale()
        r["matrice"] = M[:2].T.ravel()
    tailles, points = projette(H, np.array([4], np.uint32), np.array([(boite[0], boite[1]), (boite[2], boite[1]), (boite[2], boite[3]), (boite[0], boite[3])]), compo.pres)
    if not len(tailles):
        return compo.tout[:0]
    v = Vue(compo, H, points, compo.pres)
    if v.vide:
        return compo.tout[:0]
    plat, n, sommets = compo._numero(("à plat", o.session_uid)), compo._numero(("posé", o.session_uid)), carre(boite)
    calcul = "calcul", n, v.taille, v.matrice, POSE, np.zeros((1, 4), np.float32), [(plat, 0)], v.pose(sommets), v.finesse(sommets, (w, k)), False, False, False
    compo.attends(n, (R.tobytes(), H.tobytes(), len(compo._attente)) if not compo._attente else None, [("a_part", plat, (w, k), R), calcul])
    r = np.zeros(1, compo.tout.dtype)
    r["forme"], r["peinture"], r["opacite"], r["couleur"], r["matrice"] = _envoie(compo, ("cadre posé", o.session_uid), tailles, points), n, 1, 1, (1, 0, 0, 1, 0, 0)
    return r


def plan_du_cache(O, X):
    """Un cache se lit dans le plan du calque qu'il découpe, tel qu'on le verrait bien en face du cache → du plan du cache au monde (4, 3)"""
    A = np.eye(3)
    A[:2] = (np.linalg.inv(X) @ O)[:2][:, [0, 1, 3]]
    return O[:, [0, 1, 3]] @ np.linalg.inv(A)


def verifie(objets, ombres):
    """Ce qu'une compo en 3D ne permet pas encore. ombres : les calques penchés qui ont une ombre"""
    for o in ombres:                                    # celle d'un ancien projet passe devant son calque quand il penche (fx_juste.py) : la même image que Blender, ou rien
        if any(k == "shadow" and actif and not refus.kit("fx_juste").est(o, i, chez) for i, k, actif, chez in refus.kit("fx_pile").full(o)):
            refus.non("ombre d'un calque penché, d'un ancien projet", o)
    special = refus.kit("fusion_ordre").special
    for o in objets:
        if special(o):
            refus.non("mode de fusion dans une compo dont un calque est penché", o)
