"""Ce que la souris survole dans la liste de la timeline. Rien que l'état : liste_survol.py l'écrit, le dessin le lit.
À lire et à écrire par ce fichier (tl_survol.row), jamais par « from … import »"""

row = None                                              # ligne survolée : (calque ou dossier, propriété, composante)
spot = None                                             # case survolée : (nom, gauche, droite)
edge = None                                             # bord de colonne survolé ou tiré : sa place, en pixels
scroll = 0                                              # défilement de la liste à ce moment : si elle a bougé depuis, ce n'est plus cette ligne qui est sous la souris
held = False                                            # ce bord se tire en ce moment
title = None                                            # titre qu'on déplace : (colonne, place de la souris, place du trait ou None)
rect = None                                             # zone survolée, dans la fenêtre : (fenêtre, x0, y0, x1, y1)
taps = []                                               # f(contexte, événement) → ce que rend le clic, ou None ; essayées avant tout clic dans la liste
menus = []                                              # f() : un clic droit va ouvrir un menu
over = []                                               # f(liste en cours de dessin) : dessinées par-dessus tout le reste


def key(o, path=None, ci=None):
    """Ce qui désigne une ligne d'un dessin à l'autre"""
    return o.session_uid, path, ci


def tap(context, event):
    """Ce qu'une prise a fait du clic, ou None"""
    return next((r for r in (f(context, event) for f in taps) if r), None)


def clear():
    """Plus rien sous la souris. Rend vrai s'il y avait quelque chose"""
    global row, spot, edge, rect
    was = row, spot, edge
    row = spot = rect = None
    if not held:
        edge = None
    return any(q is not None for q in was)
