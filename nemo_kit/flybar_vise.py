"""Barre flottante : la souris qui file vers le menu ouvert passe sur les boutons voisins sans le changer."""
seen = {"at": None, "menu": None}      # dernière place de la souris, cadre du menu à l'écran


def toward(x, y):
    """Vrai si la souris, sur sa lancée, arrive dans le menu ouvert"""
    old, box = seen["at"], seen["menu"]
    seen["at"] = x, y
    if not old or not box:
        return False
    dx, dy = x - old[0], y - old[1]
    gap = (box[1] + box[3]) / 2 - y
    return dy * gap > 0 and box[0] <= x + dx * gap / dy <= box[2]
