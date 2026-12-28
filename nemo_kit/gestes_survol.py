"""Survol de la zone des barres : la zone qui s'allume, le curseur, et la case d'influence"""
import bpy
from . import decor_objets, gestes_dessin, precomp, tl_bords, tl_gestes, tlinks
from .gestes_cles import chosen, set_influence
from .gestes_zones import ease_tabs, hit
from .units import T, in_timeline


class AK_OT_influence(bpy.types.Operator):
    "Influence des clés sélectionnées"
    bl_idname = "nemo_kit.influence"
    bl_label = "Influence de l'image clé"
    bl_options = {"REGISTER", "UNDO"}
    side: bpy.props.EnumProperty(items=[("IN", "Entrante", ""), ("OUT", "Sortante", "")], options={"HIDDEN"})
    value: bpy.props.FloatProperty(name="Influence (%)", default=33.33, min=.1, max=100)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, title="Influence entrante" if self.side == "IN" else "Influence sortante")

    def execute(self, context):
        set_influence(chosen(T().all_curves(decor_objets.porteurs(context))), self.side, self.value)
        T().redraw()
        return {"FINISHED"}


class AK_OT_tl_hover(bpy.types.Operator):
    "Allume la zone sous la souris et change le curseur"
    bl_idname = "nemo_kit.tl_hover"
    bl_label = "Survol de la timeline"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if not in_timeline(context) or context.region.type != "WINDOW":
            return {"PASS_THROUGH"}
        mx, my = event.mouse_region_x, event.mouse_region_y
        held = event.value != "RELEASE" if event.type in {"LEFT_ALT", "RIGHT_ALT"} else event.alt
        if held != tlinks.alt:
            tlinks.alt = held
            context.area.tag_redraw()
        from . import graph_edit
        if graph_edit.hover(context, event):
            gestes_dessin.hover = None
            return {"PASS_THROUGH"}
        if context.scene.ak_2d:
            from . import cells, ease_strip
            if cells.hover(context, event) or ease_strip.hover(context, event):
                gestes_dessin.hover = None
                return {"PASS_THROUGH"}
        band = tl_gestes.on_band(context, mx, my)
        z = None if band else hit(context, mx, my)
        name = z[0] if z else "BAND" if band and band[1] is not None and band[1] != "MOVE" else None
        edge = None
        if name == "EDGE":
            o = precomp.ctl(z[1][0]) if isinstance(z[1][0], bpy.types.Collection) else z[1][0]
            edge = (o.session_uid, z[1][1]) if o else None
        if edge != tl_bords.over:
            tl_bords.over = edge
            context.area.tag_redraw()
        if name in (None, "KEY", "SPAN", "EASE", "K_FILL"):        # les cases d'influence suivent la souris
            tabs = ease_tabs(context.region, T().rows(context, context.region)[1], mx, my)
            now = name, tuple((round(a), round(y)) for _s, a, _b, y, _v in tabs), (mx, my) if tabs else None
        else:
            tabs, now = [], (name, (), None)
        if gestes_dessin.hover is None or now[:2] != gestes_dessin.hover[:2]:
            shape = {"K_LEFT": "SCROLL_X", "K_RIGHT": "SCROLL_X", "L_LEFT": "SCROLL_X", "L_RIGHT": "SCROLL_X", "EASE": "SCROLL_X", "EDGE": "MOVE_X", "FADE": "MOVE_X", "B_SLIP": "HAND", "BAND": "MOVE_X",
                     "K_TOP": "MOVE_X", "K_BOTTOM": "MOVE_X", "L_TOP": "MOVE_X", "L_BOTTOM": "MOVE_X", "EXPR": "TEXT", "FIELD": "TEXT", "FIELD_H": "MOVE_Y"}.get(name, "DEFAULT")
            context.window.cursor_set(shape)
            context.area.tag_redraw()
        gestes_dessin.hover = now
        return {"PASS_THROUGH"}


classes = (AK_OT_influence, AK_OT_tl_hover)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
