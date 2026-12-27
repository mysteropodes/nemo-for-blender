"""Le fond et le contour du dessin image par image : les mêmes carrés que pour les calques. Le contour est la couleur du pinceau ; le fond, celle du pot de peinture et des aplats.
Rien n'est rangé ici : la couleur est toujours celle du pinceau de Blender, ou celle qu'il prendra quand il servira."""
import bpy
from . import anim2d, pinceau_garde

FILL, LINE = "FILL", "LINE"
NOMS = {FILL: "Fill", LINE: "Pen"}                      # les pinceaux de Blender que prennent le pot et le crayon (tools.py)
SORTES = {FILL: "FILL", LINE: "DRAW"}
USINE = (.2122, 1.0, .2122)                             # le vert de Blender : le kit le remplace par du blanc


def ici(context):
    """Le calque du moment se dessine image par image. Sans zone active, dans une fenêtre détachée, le contexte n'a pas d'objet"""
    return bool(context.scene and context.scene.ak_2d and anim2d.drawn(getattr(context, "object", None)))


def pinceau(context, what):
    """Celui qu'on tient s'il est de cette sorte, sinon celui de la bibliothèque, ou None s'il n'est pas encore sorti"""
    p = context.scene.tool_settings.gpencil_paint
    b = p.brush if p else None
    if b and b.gpencil_brush_type == SORTES[what]:
        return b
    return next((q for q in pinceau_garde.liens() if q.name == NOMS[what]), None)


def read(context, what):
    b = pinceau(context, what)
    c = tuple(b.color)[:3] if b else pinceau_garde.couleur(NOMS[what]) or (1.0, 1.0, 1.0)
    return (1.0, 1.0, 1.0) if all(abs(x - y) < .001 for x, y in zip(c, USINE)) else c


def allume(context, what):
    """Le prochain geste posera-t-il cette couleur ? Le pot et les aplats posent toujours le fond"""
    from .outil_actif import current
    f = context.scene.ak_flot
    if what == LINE:
        return f.contour
    k = current(context)
    return f.rempli or k == "BUCKET" or k == "BRUSH" and context.window_manager.ak_brosse.sorte == "FILL"


def write(context, what, c):
    """c None : le geste ne pose plus cette couleur. L'un des deux reste toujours allumé"""
    setattr(context.scene.ak_flot, {FILL: "rempli", LINE: "contour"}[what], c is not None)
    if c is None:
        return
    b = pinceau(context, what)
    if b:
        b.color = c[:3]
    else:
        pinceau_garde.promet(NOMS[what], c)


def swap(context):
    f, l = (read(context, k) for k in (FILL, LINE))
    q = context.scene.ak_flot
    a, b = q.rempli, q.contour
    write(context, FILL, l)
    write(context, LINE, f)
    if a != b:                                          # un seul est allumé : c'est l'autre, maintenant
        write(context, FILL if a else LINE, None)
