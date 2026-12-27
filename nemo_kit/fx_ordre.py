"""Changer l'ordre des effets d'un calque : la pile après un déplacement, l'endroit visé par la souris, et les poignées des cartes retrouvées dans l'image du volet."""
MARQUES = 16                                            # poignées que l'on sait distinguer : plus que d'effets possibles sur un calque
SOCLE, PAS, BLEU, FLOU = 141, 3, 146, 1                 # des gris presque pareils : l'œil n'y voit qu'une couleur, le calcul y lit un numéro


def place(st, pris, avant):
    """La pile, les effets « pris » posés juste avant l'effet « avant » ; 0 : tout à la fin. Ils gardent leur ordre entre eux"""
    mine, reste = [s for s in st if s[0] in pris], [s for s in st if s[0] not in pris]
    suite = [s[0] for s in st]
    suite = suite[suite.index(avant):] if avant in suite else []
    but = next((n for n in suite if n not in pris), 0)      # lâché sur l'un des siens : le premier voisin qui ne bouge pas
    at = next((k for k, s in enumerate(reste) if s[0] == but), len(reste))
    return reste[:at] + mine + reste[at:]


def vise(y, hauts, fin=None):
    """L'effet avant lequel poser, d'après la limite entre deux cartes la plus proche de y → (numéro, hauteur). hauts : [(numéro, haut de sa carte)] ; fin : le bas de la dernière, None si on ne la voit pas"""
    L = hauts + ([(0, fin)] if fin is not None else [])
    return min(L, key=lambda q: abs(q[1] - y)) if L else None


def teinte(i):
    """La couleur de la poignée de l'effet i, de 0 à 255"""
    return SOCLE + PAS * ((i - 1) % 4), SOCLE + PAS * ((i - 1) // 4), BLEU


def dessin(i, cote=32):
    """L'image d'une poignée : trois traits, en nombres de 0 à 1"""
    c, px = [v / 255 for v in teinte(i)], []
    for y in range(cote):
        for x in range(cote):
            px += (*c, 1.0) if 5 <= x < 27 and y % 6 < 4 and 6 <= y < 22 else (0.0,) * 4
    return px


def poignees(px, u):
    """px : l'image d'une bande du volet, [ligne, colonne, couche] de 0 à 255, la ligne 0 en bas ; u : la taille de l'interface → {numéro : (x, y) du milieu de sa poignée}"""
    import numpy as np
    rangs = np.nonzero((abs(px[..., 2].astype(np.int16) - BLEU) <= FLOU).sum(1) >= 7 * u)[0]      # presque toutes les lignes s'écartent d'un coup
    a = px[rangs, :, :3].astype(np.int16)
    n = [np.rint((a[..., k] - SOCLE) / PAS).astype(int) for k in (0, 1)]
    bon = (abs(a[..., 2] - BLEU) <= FLOU) & np.logical_and.reduce([(m >= 0) & (m < 4) & (abs(a[..., k] - SOCLE - PAS * m) <= FLOU) for k, m in enumerate(n)])
    qui, out = np.where(bon, n[0] + 4 * n[1] + 1, 0), {}
    for i in set(np.unique(qui).tolist()) - {0}:
        lui = (qui == i)[(qui == i).sum(1) >= 7 * u]    # un trait entier, pas un point du décor
        L = rangs[(qui == i).sum(1) >= 7 * u]
        if len(L) >= 3 and 5 * u <= L[-1] - L[0] <= 14 * u and np.count_nonzero(np.diff(L) > 1) == 2:      # trois traits, à la bonne distance
            out[i] = float(np.nonzero(lui.any(0))[0].mean()), float(L[0] + L[-1]) / 2 + .5
    return out
