"""Le flou de mouvement d'une image filmée : la moyenne de ce qui se passe pendant que l'obturateur est ouvert, d'après le mouvement trouvé entre les images (image_entre.py).
Rien de Blender ici."""
import math
import numpy as np

PAS = 1.5                                               # points de l'image entre deux instants : au-delà, le flou montrerait des marches
MOINS, PLUS = 4, 40                                     # instants, au moins et au plus


def chemin(e):
    """De combien de points, dans la vraie taille, bouge ce qui bouge le plus entre les deux images de e"""
    if e.pareil or e.coupe or e.fondu:
        return 0.0
    d = np.maximum(np.hypot(*e.f) * (e.pf > .3), np.hypot(*e.r) * (e.pr > .3))
    return float(np.percentile(d, 99.7)) * e.a.shape[1] / e.w


def ouvert(degres, pas):
    """La demi-durée d'ouverture, en images de la vidéo. pas : images de la vidéo par image de la compo. Jamais plus loin que les images voisines"""
    return min(degres / 720 * pas, 1.0)


def grand(a, w, h):
    """a, en petit, à la taille w × h. Ligne puis colonne : bien plus vite que point par point"""
    for axe, n in ((0, h), (1, w)):
        k = a.shape[axe]
        c = np.clip((np.arange(n, dtype=np.float32) + .5) * k / n - .5, 0, k - 1.001)
        i, u = c.astype(np.int32), (c % 1).astype(np.float32).reshape((-1, 1) if axe == 0 else (1, -1))
        a = a.take(i, axe) * (1 - u) + a.take(i + 1, axe) * u
    return a


class Instants:
    """Les instants entre deux images, tirés vite : chaque point est pris tel quel dans une des deux images. Seul, un instant aurait des bords crénelés ; leur moyenne n'en a pas"""

    def __init__(self, e):
        self.e, (self.H, self.W) = e, e.a.shape[:2]
        self.source = [self.paquet(q) for q in (e.a, e.b)]
        self.x, self.y = np.arange(self.W, dtype=np.float32), np.arange(self.H, dtype=np.float32)[:, None]

    @staticmethod
    def paquet(a):
        """Un point = un seul nombre, pour le déplacer d'un coup"""
        q = np.full((*a.shape[:2], 4), 255, np.uint8)
        q[..., :a.shape[2]] = np.clip(a + .5, 0, 255)
        return q.view(np.uint32).ravel()

    def ou(self, d, t):
        """Où chaque point se lit, quand le mouvement d s'est fait pour une part t"""
        e, W, H = self.e, self.W, self.H
        x = np.clip(self.x - grand(d[0], W, H) * (W / e.w * t) + .5, 0, W - 1).astype(np.int32)
        return np.clip(self.y - grand(d[1], W, H) * (H / e.h * t) + .5, 0, H - 1).astype(np.int32) * W + x

    def tire(self, t):
        """→ hauteur × largeur × 4, en nombres de 0 à 255"""
        d, r, part = self.e.cartes(t)
        q = self.source[0].take(self.ou(d, t))
        if part.max() > .5:
            seconde = grand(part, self.W, self.H) > .5
            q = np.where(seconde, self.source[1].take(self.ou(r, 1 - t)), q)
        return q.view(np.uint8).reshape(self.H, self.W, 4)


def moyenne(entre, x, h):
    """L'image à l'instant x (en images de la vidéo), l'obturateur ouvert de x - h à x + h.
    entre(i) : ce qui se passe entre les images i et i + 1, ou None hors de la vidéo"""
    E = {i: entre(i) for i in range(math.floor(x - h + 1e-6), math.ceil(x + h - 1e-6))}
    E = {i: e for i, e in E.items() if e is not None}
    if not E:
        return None
    ici = min(E, key=lambda i: abs(i + .5 - x))
    long = max(chemin(e) for e in E.values()) * 2 * h
    if long < .7:                                       # rien ne bouge assez pour se voir flou
        return E[ici].a_l_instant(min(max(x - ici, 0.0), 1.0))
    n = int(min(max(math.ceil(long / PAS), MOINS), PLUS))
    tirages, vus = {i: Instants(e) for i, e in E.items() if not (e.pareil or e.coupe or e.fondu)}, 0
    total = np.zeros((*E[ici].a.shape[:2], 4), np.uint32)
    for k in range(n):
        u = x + h * (2 * (k + .5) / n - 1)
        i = math.floor(u)
        if i not in E or E[i].coupe and (i != ici or (u - i < .5) != (x - i < .5)):      # hors de la vidéo, ou de l'autre côté d'un changement de plan
            continue
        q = (tirages[i].tire(u - i) if i in tirages else Instants.paquet(E[i].a_l_instant(u - i)).view(np.uint8).reshape(total.shape)).astype(np.uint16)
        total += q * q                                  # les lumières s'additionnent : une lampe qui file laisse une traînée claire
        vus += 1
    return np.sqrt(total[..., :E[ici].a.shape[2]].astype(np.float32) / vus) if vus else E[ici].a_l_instant(min(max(x - ici, 0.0), 1.0))
