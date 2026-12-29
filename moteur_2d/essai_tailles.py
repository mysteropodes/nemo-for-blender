"""De très grandes images, et très chargées : python3 essai_tailles.py <bibliothèque>, ou par Blender, qui apporte numpy.
Vello en laisse le bas vide, ou les rend noires, sans prévenir ; le moteur les dessine par bandes (src/charge.rs). Chaque carré posé doit se voir à sa place, et rien d'autre."""
import os
import sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pont"))
import du_kit  # noqa: F401 — avant les modules du moteur
import moteur

bon = True
for largeur, hauteur, combien in ((1920, 1080, 200), (3840, 2160, 2000), (7680, 4320, 300), (7680, 4320, 6000), (1080, 8000, 300)):
    hasard = np.random.default_rng(combien)
    pas = 40
    voulu = np.zeros((hauteur // pas, largeur // pas, 3), np.uint8)
    q = np.zeros(combien, moteur.CALQUE)
    x, y = hasard.integers(0, voulu.shape[1], combien), hasard.integers(0, voulu.shape[0], combien)
    q["couleur"] = hasard.integers(0, 2, (combien, 3))
    q["forme"], q["opacite"] = 1, 1
    q["matrice"][:, 0] = q["matrice"][:, 3] = 1
    q["matrice"][:, 4], q["matrice"][:, 5] = x * pas, y * pas
    for i in range(combien):
        voulu[y[i], x[i]] = q["couleur"][i] * 255
    with moteur.Moteur(sys.argv[-1], largeur, hauteur) as m:
        m.fond(0, 0, 0, 1)
        m.forme(1, [4], np.array([(0, 0), (pas, 0), (pas, pas), (0, pas)], np.float32))
        vu = m.image(q)[:hauteur // pas * pas, :, :3]
        faux = int((vu != voulu.repeat(pas, 0).repeat(pas, 1)).any(2).sum())
        bon &= faux == 0
        print(f"BANC {'ok' if not faux else 'ECHEC'} {largeur} × {hauteur}, {combien} calques : {faux} points faux, {m.temps[3] * 1000:.0f} ms", flush=True)
print("RESULTAT", "ok" if bon else "ECHEC")
sys.exit(not bon)
