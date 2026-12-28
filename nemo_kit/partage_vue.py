"""Travailler à plusieurs : voir les autres dans la compo. Leur souris avec leur nom, un cadre à leur couleur autour de ce qu'ils tiennent."""
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import partage_colis, partage_empreinte as E, partage_messages, partage_session as PS, remarques_vue
from .gfx import Pen, text, width
from .reperes import T, comp_view, gesture, in_comp
from .rulers import rgb

_poignees, _touches = [], []


def _cadre(c, o):
    """Le rectangle d'un calque à l'écran"""
    P = [location_3d_to_region_2d(c.region, c.region_data, o.matrix_world @ Vector(q)) for q in o.bound_box] if o.type != "EMPTY" else [location_3d_to_region_2d(c.region, c.region_data, o.matrix_world.translation)]
    P = [p for p in P if p is not None]
    return (min(p.x for p in P), min(p.y for p in P), max(p.x for p in P), max(p.y for p in P)) if P else None


def _dessine():
    c, s = bpy.context, PS.ouverte()
    if s is None or not s.ici or not in_comp(c.scene) or not comp_view(c) or c.screen.is_animation_playing:
        return
    ici = [(n, q) for n, q in s.ici.items() if q["c"] == c.scene.get(E.PART) and n in s.gens and n != s.moi]
    if not ici:
        return
    p, u, mots, k, L = Pen(), T().px, [], remarques_vue.Cadre(c), partage_colis.locaux()
    for n, q in ici:
        g = s.gens[n]
        for i in q["s"][:40]:
            o = L.get(i)
            r = _cadre(c, o) if o is not None and o.name in c.view_layer.objects else None
            if r:
                p.rect(r[0] - u(3), r[1] - u(3), r[2] + u(3), r[3] + u(3), (0, 0, 0, 0), 0, rgb(g["teinte"], .9), u(1.5))
        if q["p"] and k.bon:
            x, y = k.vue(*q["p"])
            w = width(g["nom"], u(10)) + u(10)
            p.tri((x, y), (x + u(4), y - u(15)), (x + u(12), y - u(9)), rgb(g["teinte"]))
            p.rect(x + u(10), y - u(30), x + u(10) + w, y - u(14), rgb(g["teinte"]), u(4))
            mots.append((x + u(15), y - u(26), g["nom"]))
    p.flush()
    for x, y, t in mots:
        text(x, y, t, u(10), (1, 1, 1, 1))


class AK_OT_partage_souris(bpy.types.Operator):
    """Dit aux autres où est la souris"""
    bl_idname = "nemo_kit.partage_souris"
    bl_label = "Souris partagée"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, _context):
        return PS.ouverte() is not None

    def invoke(self, context, event):
        s, r = PS.ouverte(), context.region
        x, y = (event.mouse_x - r.x, event.mouse_y - r.y) if r is not None else (-1, -1)
        if comp_view(context) and r is not None and r.type == "WINDOW" and 0 <= x < r.width and 0 <= y < r.height:
            k = remarques_vue.Cadre(context)
            if k.bon:
                u, v = k.image(x, y)
                s.souris = [round(max(-4, min(5, u)), 4), round(max(-4, min(5, v)), 4)]
        return {"PASS_THROUGH"}


def _pendant():
    """Un geste en cours garde les mouvements pour lui : le raccourci ne les reçoit plus. Appelée d'ici, la commande lit la dernière place de la souris dans la fenêtre"""
    if not gesture():
        return
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas if len(w.modal_operators) else ():
            r = next((r for r in a.regions if r.type == "WINDOW"), None) if a.type == "VIEW_3D" else None
            if r is not None:
                with bpy.context.temp_override(window=w, area=a, region=r):
                    bpy.ops.nemo_kit.partage_souris("INVOKE_DEFAULT")


def register():
    bpy.utils.register_class(AK_OT_partage_souris)
    if not bpy.app.background:
        _poignees.append(bpy.types.SpaceView3D.draw_handler_add(_dessine, (), "WINDOW", "POST_PIXEL"))
        partage_messages.REGARDE.append(_pendant)
        kc = bpy.context.window_manager.keyconfigs.addon
        if kc:
            km = kc.keymaps.new(name="3D View", space_type="VIEW_3D")
            _touches.append((km, km.keymap_items.new("nemo_kit.partage_souris", "MOUSEMOVE", "ANY", any=True)))


def unregister():
    for h in _poignees:
        bpy.types.SpaceView3D.draw_handler_remove(h, "WINDOW")
    for km, i in _touches:
        km.keymap_items.remove(i)
    if _pendant in partage_messages.REGARDE:
        partage_messages.REGARDE.remove(_pendant)
    _poignees.clear()
    _touches.clear()
    bpy.utils.unregister_class(AK_OT_partage_souris)
