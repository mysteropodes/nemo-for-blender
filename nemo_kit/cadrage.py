"""Un plan filmé dans une feuille plus grande que l'image : la compo dessinée est posée dans une autre, et deux clés de position et d'échelle l'y font glisser d'un cadre à l'autre.
Rien que des clés ordinaires : le plan se retouche comme n'importe quel calque, et se rend sans le kit."""
import bpy
from . import comp, comp_layer
from .comp import PX
from .reperes import T

MARQUE = "ak_cadrage"                                   # sur le calque du plan filmé : ses clés viennent des cadres
FEUILLES = {"image": (1, 1), "marge": (1.25, 1.25), "pano": (2, 1.12), "haut": (1.12, 1.9)}


def feuille(quoi, w, h):
    """La taille de la feuille pour une image de w × h, en pixels pairs : les vidéos y tiennent"""
    a, b = FEUILLES[quoi]
    return round(w * a / 2) * 2, round(h * b / 2) * 2


def depart(quoi, w, h):
    """Les deux cadres proposés pour cette feuille : (x, y du centre depuis le milieu de la feuille, largeur)"""
    W, H = feuille(quoi, w, h)
    x, y = (W - w) / 2, (H - h) / 2
    return {"image": ((0, 0, w), (0, 0, w * .6)), "marge": ((0, 0, W), (0, 0, w * .75)), "pano": ((-x, 0, w), (x, 0, w)), "haut": ((0, y, w), (0, -y, w))}[quoi]


def borne(c, w, h, W, H):
    """Un cadre garde la forme de l'image et reste sur la feuille"""
    x, y, l = c
    l = max(w * .1, min(l, W, H * w / h))
    a, b = (W - l) / 2, (H - l * h / w) / 2
    return max(-a, min(a, x)), max(-b, min(b, y)), l


def coins(c, w, h):
    x, y, l = c
    m = l * h / w
    return [(x + i * l / 2, y + j * m / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def tire(c, i, dx, dy, w, h, W, H):
    """Le coin i suit la main, le coin d'en face ne bouge pas"""
    sx, sy = (-1, 1, 1, -1)[i], (-1, -1, 1, 1)[i]
    x, y, l = c
    m = l * h / w
    a, b = x - sx * l / 2, y - sy * m / 2
    n = max(l + sx * dx, (m + sy * dy) * w / h)
    n = max(w * .1, min(n, W / 2 - sx * a, (H / 2 - sy * b) * w / h))
    return a + sx * n / 2, b + sy * n * h / w / 2, n


# ---------------------------------------------------------------- le plan filmé
def plans(s):
    """[(scène, calque)] : là où cette feuille est filmée"""
    return [(q, o) for q in bpy.data.scenes if q != s for o in q.objects if o.get(MARQUE) and o.get(comp_layer.COMP) == s]


def valeurs(c, w):
    """(x, y, échelle) du calque pour que ce cadre remplisse l'image"""
    k = w / c[2]
    return -c[0] * k / PX, c[1] * k / PX, k


def _courbe(o, chemin, i, a, b, va, vb):
    """Deux clés adoucies. Les clés déjà là gardent leur moment et leur courbe, seules leurs valeurs changent"""
    fc = next((q for q in T().curves_of(o) if q.data_path == chemin and q.array_index == i), None)
    if fc is None or len(fc.keyframe_points) < 2:
        for f, v in ((a, va), (b, vb)):
            getattr(o, chemin)[i] = v
            o.keyframe_insert(chemin, index=i, frame=f)
        fc = next(q for q in T().curves_of(o) if q.data_path == chemin and q.array_index == i)
        for q in fc.keyframe_points:
            q.interpolation, q.handle_left_type, q.handle_right_type = "BEZIER", "AUTO_CLAMPED", "AUTO_CLAMPED"
    else:
        for q, v in ((fc.keyframe_points[0], va), (fc.keyframe_points[-1], vb)):
            q.co_ui.y = v
    fc.update()


def regle(q, o, A, B, w):
    """Les clés du plan filmé disent ces deux cadres"""
    a, b = valeurs(A, w), valeurs(B, w)
    for chemin, i, n in (("location", 0, 0), ("location", 1, 1), ("scale", 0, 2), ("scale", 1, 2)):
        _courbe(o, chemin, i, q.frame_start, q.frame_end, a[n], b[n])


def filme(context, s, A, B, w, h):
    """Une compo neuve à la taille de l'image, où la feuille glisse du cadre A au cadre B → (compo, calque)"""
    q = bpy.data.scenes.new(f"{s.name} filmé")
    comp.like(q, s)
    q.render.resolution_x, q.render.resolution_y = w, h
    comp.place_camera(q, "2D")
    q.ak_timeline = True
    context.window.scene = q
    o = comp_layer.place(context, s)
    if o is None:
        return q, None
    o[MARQUE] = 1
    regle(q, o, A, B, w)
    q.frame_set(q.frame_start)
    return q, o
