"""Tirer un effet, un préréglage ou un média de son volet jusqu'à un calque, dans la vue ou dans la timeline. Lâché sur un calque choisi, il va à tous ceux qui le sont"""
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import calques_dessous, cadres, dossier, edit_depot
from .gfx import Pen
from .reperes import T, a_blender, in_comp
from .sous_souris import under
from .style import ACCENT, rgb

_ici = {"nom": "", "vue": None, "liste": None}          # le calque visé, et les deux dessins inscrits le temps du geste


def vise(context, event):
    """(sur la compo ou sa timeline ?, calque sous la souris ou None), dans n'importe quelle fenêtre"""
    q = edit_depot.calque(context, event)
    if q:                                               # dans le mode Edit : le plan sous la souris
        return True, q[0]
    s, q = context.scene, under(context, event.mouse_x, event.mouse_y)
    if q is None or not in_comp(s) or context.mode != "OBJECT":
        return False, None
    w, a, r, x, y = q
    liste = a.type == "DOPESHEET_EDITOR" and r.type in {"WINDOW", "CHANNELS"} and s.ak_timeline and not s.ak_2d and not a_blender(a.spaces.active)
    if not liste and (a.type != "VIEW_3D" or r.type != "WINDOW"):
        return False, None
    with context.temp_override(window=w, screen=w.screen, area=a, region=r):
        if not liste:
            L = calques_dessous.sous(bpy.context, x, y)
            return True, next((o for o in L if o.select_get()), L[0] if L else None)
        rows, subs, haut, _h = T().rows(bpy.context, r)
        ligne, sous = T().row_at(rows, haut, y), T().row_at(subs, haut, y)
    o = ligne[1] if ligne else dossier.ctl(sous[0]) if sous and sous[1] == T().ROW_FOLDER else sous[0] if sous else None
    return True, o if isinstance(o, bpy.types.Object) and not o.hide_select else None


# ---------------------------------------------------------------- montrer où il ira
def _vue():
    c = bpy.context
    o = c.scene.objects.get(_ici["nom"]) if _ici["nom"] else None
    if o is None or c.region_data is None:
        return
    B = cadres.box(o)
    (x0, x1), (y0, y1) = ((min(L), max(L)) for L in ([v.x for v in B], [v.y for v in B]))
    z = max(v.z for v in B)
    P = [location_3d_to_region_2d(c.region, c.region_data, o.matrix_world @ Vector((x, y, z))) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    if all(P):
        p = Pen()
        p.line([tuple(q) for q in P], rgb(ACCENT), 2.5 * c.preferences.system.ui_scale, True)
        p.flush()


def _liste():
    c = bpy.context
    if not _ici["nom"] or not c.scene.ak_timeline or c.region is None or a_blender(c.area.spaces.active):
        return
    rows, subs, haut, _h = T().rows(c, c.region)
    o = c.scene.objects.get(_ici["nom"])
    d = dossier.folder(o, c.scene) if dossier.is_ctl(o) else None
    q = next(((y0, y1) for _i, x, y0, y1 in rows if x == o), None) or next(((s[2], s[3]) for s in subs if d and s[1] == T().ROW_FOLDER and s[0] == d), None)
    if q and q[1] <= haut:
        u, p = c.preferences.system.ui_scale, Pen()
        p.rect(1 * u, q[0] + 1 * u, c.region.width - 1 * u, q[1] - 1 * u, rgb(ACCENT, .18), 3 * u, rgb(ACCENT), 1.6 * u)
        p.flush()


def commence():
    _ici["vue"] = bpy.types.SpaceView3D.draw_handler_add(_vue, (), "WINDOW", "POST_PIXEL")
    _ici["liste"] = bpy.types.SpaceDopeSheetEditor.draw_handler_add(_liste, (), "CHANNELS", "POST_PIXEL")


def finit():
    edit_depot.fini()
    if _ici["vue"]:
        bpy.types.SpaceView3D.draw_handler_remove(_ici["vue"], "WINDOW")
        bpy.types.SpaceDopeSheetEditor.draw_handler_remove(_ici["liste"], "CHANNELS")
    _ici.update(nom="", vue=None, liste=None)
    T().redraw()


def montre(o):
    _ici["nom"] = o.name if o else ""


def suit(context, event, nom, partout, essai=""):
    """La souris avance. partout : ce qu'on tire n'a pas besoin d'un calque → vrai si on peut le lâcher là"""
    dedans, o = vise(context, event)
    montre(o)
    edit_depot.essaie(o, essai)
    bon = dedans and (partout or o is not None)
    context.window.cursor_modal_set("CROSSHAIR" if bon else "HAND" if not dedans else "STOP")
    qui = (dossier.folder(o, context.scene) if o and dossier.is_ctl(o) else o)
    context.workspace.status_text_set(f"Poser « {nom} » sur « {qui.name} »" if bon and qui else f"Poser « {nom} » : lâcher sur un calque, dans la vue ou dans la timeline")
    T().redraw()
    return bon


def choisit(context, event, partout):
    """Lâché : le calque visé devient le choix, s'il n'en fait pas déjà partie → faux si l'endroit ne va pas"""
    dedans, o = vise(context, event)
    if o is None or not dedans:
        return dedans and partout
    edit_depot.amene(o)
    if not o.select_get():
        T().pick(context, [o])
    context.view_layer.objects.active = o
    return True
