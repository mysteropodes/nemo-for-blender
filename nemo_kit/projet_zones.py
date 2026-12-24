"""Où est chaque chose dans le panneau Projet. Il est dessiné par nous : c'est donc à nous de savoir ce qui est sous la souris."""
_all = {}                                               # région → [(x0, y0, x1, y1, genre, clé)] ; la dernière est dessus
over = {"region": 0, "kind": "", "arg": "", "rect": None}      # ce qui est survolé, et la région en pixels de fenêtre


def start(region):
    """Un nouveau dessin : on repart de rien"""
    L = _all[region.as_pointer()] = []
    return L


def hit(region, x, y, kinds=None):
    """(genre, clé) sous la souris, ("", "") si rien"""
    for x0, y0, x1, y1, kind, arg in reversed(_all.get(region.as_pointer(), ())):
        if x0 <= x < x1 and y0 <= y < y1 and (kinds is None or kind in kinds):
            return kind, arg
    return "", ""


def box(region, kind, arg=None):
    """Le cadre d'une chose, None si elle n'est pas à l'écran"""
    return next((q[:4] for q in _all.get(region.as_pointer(), ()) if q[4] == kind and arg in (None, q[5])), None)


def hot(region, kind, arg=""):
    """Est-ce que c'est ce que survole la souris ?"""
    return over["region"] == region.as_pointer() and (over["kind"], over["arg"]) == (kind, arg)


def clear():
    over.update(region=0, kind="", arg="", rect=None)
