"""Le moteur 2D et la place des images sur la carte : des images neuves à chaque dessin ne font jamais oublier celles du moment"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import moteur_2d as M
COTE, N = 1200, 16                                      # seize images de 1200 points : un tiers de la planche par dessin
def dessin(m, tour):
    """Chaque image remplit sa case, d'une couleur qui ne sert qu'à ce tour → les cases mal peintes"""
    q = np.zeros(N, M.CALQUE); q["forme"] = q["peinture"] = np.arange(N) + 1; q["opacite"], q["matrice"] = 1, (1, 0, 0, 1, 0, 0)
    for k in range(N):
        x, y = k % 4 * 16, k // 4 * 16; p = np.full((COTE, COTE, 4), 255, np.uint8); p[..., 0], p[..., 1], p[..., 2] = 40 + 12 * k, 30 * tour, 90
        m.forme(k + 1, [4], [(x, y), (x + 16, y), (x + 16, y + 16), (x, y + 16)]); m.peinture(k + 1, p, (16 / COTE, 0, 0, 16 / COTE, x, y))
    i = m.image(q); return [k for k in range(N) if np.abs(i[k // 4 * 16 + 8, k % 4 * 16 + 8].astype(int) - (40 + 12 * k, 30 * tour, 90, 255)).max() > 2]
if M.bibliotheque() is None: ok("pas de moteur 2D sur cette machine", True)
else:
    with M.Moteur(M.bibliotheque(), 64, 64) as m:
        m.fond(0, 0, 0); F = [dessin(m, t) for t in range(7)]; ok("sept dessins de suite, chacun avec toutes ses images", not any(F), F)
    with M.Moteur(M.bibliotheque(), 64, 64) as m:
        m._place = lambda _L: None; m.fond(0, 0, 0); F = [dessin(m, t) for t in range(7)]; print("INFO sans faire de place, cases oubliées :", F)
    def melange(G, V, tours, tailles):
        """G images gardées d'un dessin à l'autre, V neuves à chaque fois → les cases mal peintes, et combien de fois il a fallu faire de la place"""
        n = G + V; q = np.zeros(n, M.CALQUE); q["forme"] = q["peinture"] = np.arange(n) + 1; q["opacite"], q["matrice"] = 1, (1, 0, 0, 1, 0, 0); F, T = [], 0
        with M.Moteur(M.bibliotheque(), 128, 64) as m:
            fois, f0 = [], m._planche.prepare; m._planche.prepare = lambda *z: (lambda C: (fois.append(C is not None), C)[1])(f0(*z)); m.fond(0, 0, 0)
            for t in range(tours):
                for k in range(0 if not t else G, n):
                    x, y = k % 8 * 16, k // 8 * 16; w, h = tailles(k, t); p = np.full((h, w, 4), 255, np.uint8); p[..., 0], p[..., 1], p[..., 2] = 40 + 6 * k, 30 * (t % 8) * (k >= G), 90
                    m.forme(k + 1, [4], [(x, y), (x + 16, y), (x + 16, y + 16), (x, y + 16)]); m.peinture(k + 1, p, (16 / w, 0, 0, 16 / h, x, y))
                i = m.image(q); F.append([k for k in range(n) if np.abs(i[k // 8 * 16 + 8, k % 8 * 16 + 8].astype(int) - (40 + 6 * k, 30 * (t % 8) * (k >= G), 90, 255)).max() > 2])
        return F, sum(fois)
    F, n = melange(24, 6, 9, lambda k, t: (1200, 1200)); ok("de grandes images gardées et des neuves à chaque dessin : aucune n'est oubliée", not any(F), (F, n))
    hasard = np.random.default_rng(3); F, n = melange(10, 8, 14, lambda k, t: tuple(int(v) for v in hasard.integers(300, 1900, 2))); ok("de toutes les tailles : aucune n'est oubliée", not any(F), (F, n))
    F, n = melange(6, 3, 9, lambda k, t: (1000, 1000)); ok("ce qui tient ne fait jamais vider la planche", not any(F) and n == 0, (F, n))
print("FIN")
