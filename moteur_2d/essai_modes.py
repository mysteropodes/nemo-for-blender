"""Les 32 modes de fusion du moteur contre les formules du kit : python3 essai_modes.py <bibliothèque>, ou par Blender, qui apporte numpy.
Deux calques qui se chevauchent, sans fond puis sur un fond, avec des opacités ; les bords sont sur des pixels entiers."""
import os
import sys
import numpy as np
sys.dont_write_bytecode = True
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(ICI, "pont")]
import fabrique_modes
import du_kit  # noqa: F401 — avant les modules du moteur
import moteur

L, H = 64, 48
T = moteur.CALQUE
dec = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
enc = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


class Nombres:
    """Les formules du kit sur des tableaux entiers, avec les nombres courts des cartes graphiques"""
    F = {"ADD": np.add, "SUBTRACT": np.subtract, "MULTIPLY": np.multiply, "DIVIDE": np.divide, "MINIMUM": np.minimum, "MAXIMUM": np.maximum, "POWER": np.power,
         "LESS_THAN": lambda a, b: (a < b).astype("f4"), "ABSOLUTE": np.abs, "SQRT": np.sqrt, "FRACT": lambda a: a - np.floor(a)}

    def math(self, nom, *v):
        return self.F[nom](*(np.asarray(q, "f4") for q in v))


def attendu(M, mode, calques, fond):
    """Le même mélange par le kit. « Normal » y est un simple recouvrement en linéaire (fusion.group), pas la formule de la table"""
    y, x = np.mgrid[0:H, 0:L].astype("f4")
    A, a = [np.zeros((H, L), "f4")] * 3, np.zeros((H, L), "f4")
    for i, (couleur, opacite, (x0, y0, x1, y1)) in enumerate(calques):
        c = np.where((x >= x0) & (x < x1) & (y >= y0) & (y < y1), np.float32(opacite), np.float32(0))
        if i and mode != "NORMAL":
            A, a = M.run(mode, A, a, [np.float32(v) * c for v in couleur], c, [x, y, 0.0], Nombres())
        else:
            A, a = [q * (1 - c) + np.float32(v) * c for q, v in zip(A, couleur)], a * (1 - c) + c
    A, a = [v + f * fond[3] * (1 - a) for v, f in zip(A, fond)], a + fond[3] * (1 - a)
    return np.stack([*(enc(np.clip(v / np.maximum(a, 1e-6), 0, 1)) for v in A), a], -1) * 255


def lance(chemin):
    M, pire, rng = fabrique_modes.modes(), 0, np.random.default_rng(7)
    with moteur.Moteur(chemin, L, H) as m:
        m.forme(1, [4], np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32))
        for rang, mode in [*enumerate(M.ORDER), *((i + 56, k + "+") for i, k in enumerate(M.ORDER))]:       # puis les mêmes, qui gardent la transparence du dessous
            for tour in range(4):
                fond = (0, 0, 0, 0) if tour % 2 else (*dec(np.round(rng.random(3) * 255) / 255), 1)
                C = dec(np.round(rng.random((2, 3)) * 255) / 255)
                calques = [(C[0], [1, .6][tour // 2], (8, 8, 40, 32)), (C[1], [1, .75][tour // 2], (24, 16, 56, 40))]
                q = np.zeros(2, T)
                for i, (c, o, (x0, y0, x1, y1)) in enumerate(calques):
                    q[i] = (1, rang if i else 0, o, c, (x1 - x0, 0, 0, y1 - y0, x0, y0), 0, 0, 0, 0)
                m.fond(*map(float, fond))
                a, b = attendu(M, mode, calques, fond), m.image(q).astype(float)
                vu = a[:, :, 3] > 1                      # une couleur sans opacité ne veut rien dire
                e = max(np.abs(a - b)[:, :, :3][vu].max(initial=0), np.abs(a - b)[:, :, 3].max())
                pire = max(pire, e)
                if e > 1.6:
                    print("ECHEC", mode, "tour", tour, "écart", round(float(e), 2), "pixels", int((np.abs(a - b).max(-1) > 1.6)[vu].sum()))
    print("RESULTAT", "ok" if pire <= 1.6 else "ECHEC", "écart le plus grand", round(float(pire), 2), "sur 255")
    return pire <= 1.6


if __name__ == "__main__":
    sys.exit(not lance(sys.argv[-1]))
