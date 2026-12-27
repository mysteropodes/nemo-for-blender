"""Où ouvrir un viewer de plus : là où le plus petit de tous reste le plus grand. En colonne, à parts égales, tant qu'il y a de la hauteur ; en grille ensuite"""
from . import dispo_arbre

BARRES, MARGES = 52, 28                                 # ce que prennent les deux barres d'un viewer, et le tour de l'image, en points d'interface


def visibles(n, L, boite, forme):
    """La hauteur de l'image dans chacun de ces viewers, de la plus petite à la plus grande. forme : largeur / hauteur de la compo"""
    R = dispo_arbre.rects(n, (0, 0, *boite))
    return sorted(max(0, min((R[k][2] - R[k][0] - MARGES) / forme, R[k][3] - R[k][1] - BARRES - MARGES)) for k in L)


def ajoute(n, k, ici, boite, forme):
    """L'arbre des volets avec le viewer k ; ici : ceux qui y sont déjà"""
    if not ici:
        return dispo_arbre.pose(n, k, ["VIEW"], "droite", None, boite)
    choix = [dispo_arbre.pose(n, k, [q], c, None, boite) for q in ici for c in ("bas", "droite")]
    if len(ici) > 1 and dispo_arbre.reunies(n, ici):
        R = dispo_arbre.rects(n, (0, 0, *boite))
        _x0, y0, _x1, y1 = dispo_arbre.cadre(R, ici)
        choix.insert(0, dispo_arbre.pose(n, k, ici, "bas", (y1 - y0) / (len(ici) + 1), boite))
    return max(choix, key=lambda q: [round(v) for v in visibles(q, [*ici, k], boite, forme)])
