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
        avant, M.PLANCHE = M.PLANCHE, 1e18; m.fond(0, 0, 0); F = [dessin(m, t) for t in range(7)]; M.PLANCHE = avant; print("INFO sans faire de place, cases oubliées :", F)
print("FIN")
