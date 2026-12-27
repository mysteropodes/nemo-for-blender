"""Les vues 3D d'une compo, comme dans le menu d'After : la caméra, les six faces, et trois vues libres qu'on tourne. Dans une compo, X va à droite, Y en haut, Z vers celui qui regarde."""
import math
from mathutils import Euler, Matrix, Quaternion, Vector

PX = 100.0                                              # pixels de la compo pour une unité (comp.py)
VUES = (("CAMERA", "Caméra active"), ("FACE", "Face"), ("GAUCHE", "Gauche"), ("DESSUS", "Dessus"), ("DOS", "Dos"), ("DROITE", "Droite"), ("DESSOUS", "Dessous"),
        ("LIBRE1", "Vue libre 1"), ("LIBRE2", "Vue libre 2"), ("LIBRE3", "Vue libre 3"))
NOMS = dict(VUES)
ANGLES = {"FACE": (0, 0), "GAUCHE": (0, -90), "DESSUS": (-90, 0), "DOS": (0, 180), "DROITE": (0, 90), "DESSOUS": (90, 0), "LIBRE1": (-22, -32), "LIBRE2": (-22, 32), "LIBRE3": (-50, 0)}
RECUL = 50 / 36                                         # la vue libre a l'objectif d'une nouvelle caméra de compo : 50 mm
LOIN = 500.0                                            # ce qu'une face voit devant et derrière le milieu de la compo, en unités
TIRE = math.radians(.35)                                # par pixel de souris


def libre(k):
    return k.startswith("LIBRE")


def angle(k):
    """L'orientation de départ d'une vue"""
    x, y = ANGLES[k]
    return Euler((math.radians(x), math.radians(y), 0)).to_quaternion()


def nom(q, perspective):
    """La vue qui a cette orientation, ou « LIBRE » : une vue libre qu'on a tournée"""
    for k in ANGLES:
        if libre(k) == perspective and abs(angle(k).dot(q)) > .999999:
            return k
    return "LIBRE"


def tourne(q, dx, dy):
    """La souris tire de (dx, dy) pixels : on tourne autour du milieu, l'horizon reste droit"""
    return Quaternion((0, 1, 0), -dx * TIRE) @ q @ Quaternion((1, 0, 0), dy * TIRE)


def regard(k, q, large, cote, cx, cy, taille):
    """(vue, projection) d'une zone de cette taille. large : pixels de l'écran pour un point de la compo ; cote : son plus grand côté, en points ; (cx, cy) : le milieu de la compo, depuis celui de la zone"""
    u = large * PX                                      # pixels de l'écran pour une unité, au milieu de la compo
    g, d, b, h = (-taille[0] / 2 - cx) / u, (taille[0] / 2 - cx) / u, (-taille[1] / 2 - cy) / u, (taille[1] / 2 - cy) / u
    if libre(k):
        loin = cote / PX * RECUL
        n, f = loin / 50, loin + 2 * LOIN
        g, d, b, h = (v * n / loin for v in (g, d, b, h))
        p = Matrix(((2 * n / (d - g), 0, (d + g) / (d - g), 0), (0, 2 * n / (h - b), (h + b) / (h - b), 0), (0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)), (0, 0, -1, 0)))
    else:
        loin = LOIN
        p = Matrix(((2 / (d - g), 0, 0, -(d + g) / (d - g)), (0, 2 / (h - b), 0, -(h + b) / (h - b)), (0, 0, -1 / LOIN, -1), (0, 0, 0, 1)))
    return Matrix.Translation((0, 0, -loin)) @ q.to_matrix().to_4x4().inverted(), p


def ecran(m, p, taille):
    """Un point de l'espace, en pixels de la zone. None : derrière celui qui regarde. m : projection @ vue"""
    v = m @ Vector((*p, 1))
    return ((v.x / v.w + 1) / 2 * taille[0], (v.y / v.w + 1) / 2 * taille[1]) if v.w > 1e-6 else None
