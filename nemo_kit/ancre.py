"""Point d'ancrage : le lire, sans rien changer au calque"""
from mathutils import Matrix, Vector
from .comp import PX

KEY, HOME, PATH, NAME = "ak_anc", "ak_anc0", '["ak_anc"]', "AK Ancrage "      # valeur affichée et place de l'origine, en pixels depuis le coin haut gauche du calque
SIDE = (-1, 1, 1)                                       # sens du recul : After compte Y vers le bas et Z vers le fond


def on(o):
    return KEY in o


def point(o, v=None):
    """L'ancrage dans le repère du dessin"""
    if not on(o):
        return Vector()
    v, h = v or o[KEY], o[HOME]
    return Vector([(a - b) / PX * -s for a, b, s in zip(v, h, SIDE)])


def offset(o, v=None):
    return Matrix.Translation(-point(o, v))


def mat(o):
    """Matrice du calque sans son ancrage : sa place est celle du point d'ancrage. C'est elle qu'on range et qu'on réécrit"""
    return o.matrix_world @ Matrix.Translation(point(o)) if on(o) else o.matrix_world.copy()


def last(o):
    """L'ancrage se retire en dernier, une fois le calque posé sur le tracé qu'il suit"""
    for n in [c.name for c in o.constraints if c.name.startswith(NAME)]:
        o.constraints.move(o.constraints.find(n), len(o.constraints) - 1)


def zero(o):
    """Ce que les expressions comptent comme zéro : le coin haut gauche pour une image, un solide ou un dossier, l'origine du dessin pour un texte ou une forme, comme dans After"""
    if "ak_anc_zero" in o:                              # la compo posée a pris la place d'un texte ou d'une forme : ses expressions comptent comme avant
        return list(o["ak_anc_zero"])
    return [0.0, 0.0, 0.0] if o.type == "MESH" else list(o[HOME])


# ---------------------------------------------------------------- dans la vue
def world(o):
    """Place du point d'ancrage dans la compo"""
    return o.matrix_world @ point(o)
