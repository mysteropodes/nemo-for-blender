"""Le contour des calques dans les vues 3D : de côté ou de dessus, un calque plat n'a pas d'épaisseur, on ne verrait rien. Chacun à la couleur de son étiquette, les calques choisis plus marqués"""
import bpy
from mathutils import Vector
from . import cadres, dossier, espace, vues3d
from .gfx import Pen
from .reperes import in_comp
from .tl_data import tint_of

SANS = {"CAMERA", "LIGHT", "EMPTY", "SPEAKER"}
PLAT = 1e-4
_poignee = None


def calques(s):
    """Ceux qu'on voit à cette image ; une compo posée compte pour un seul calque, un dossier non"""
    vl, chez = s.view_layers[0], dossier.homes(s)
    L = [o for o in vl.objects if o is not None and ("ak_cp" in o or o.type not in SANS and not dossier.inner(o)) and o.visible_get(view_layer=vl)]
    return [o for o in L if not any(k is not None and k != o and "ak_cp" in k for k in map(dossier.ctl, chez.get(o, ())))]


def aretes(o):
    """Les arêtes de son cadre, dans l'espace : quatre s'il est plat, douze s'il est épais"""
    B = cadres.box(o)
    (x0, y0, z0), (x1, y1, z1) = ([f(p[i] for p in B) for i in range(3)] for f in (min, max))
    F = [[o.matrix_world @ Vector(q) for q in ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))] for z in ((z0, z1) if z1 - z0 > PLAT else (z0,))]
    return [(f[i], f[(i + 1) % 4]) for f in F for i in range(4)] + (list(zip(*F)) if len(F) > 1 else [])


def releve(s):
    """(choisi ?, couleur, arêtes) de chaque calque, là où il est maintenant"""
    return [(o.select_get(view_layer=s.view_layers[0]), tint_of(o)[:3], aretes(o)) for o in calques(s)]


def contours(p, L, m, taille, ton=tuple):
    """L : ce que rend releve. m : projection @ vue. ton : ce que l'éditeur demande pour une couleur juste"""
    for choisi, c, A in L:
        c = ton((*c, 1 if choisi else .7))
        for a, b in A:
            a, b = (vues3d.ecran(m, q, taille) for q in (a, b))
            if a and b:
                p.line((a, b), c, 2 if choisi else 1)


def _draw():
    """Dans la vue principale, quand elle ne montre pas la caméra"""
    c = bpy.context
    r3, r = c.region_data, c.region
    if r3 is None or r3.view_perspective == "CAMERA" or not in_comp(c.scene) or not c.space_data.overlay.show_overlays or espace.active(c):
        return
    p = Pen()
    contours(p, releve(c.scene), r3.perspective_matrix, (r.width, r.height))
    p.flush()


def register():
    global _poignee
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
