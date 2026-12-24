"""Les intervalles : leurs réglages dans un volet"""
import bpy
from . import anim2d, kease_appel, reperes
from .reperes import in_comp
from .tween import EASES, cut_curve, here
from .tween_lu import read


def card(l, context):
    """Le contenu du volet « Intervalle »"""
    s, h = context.scene, here(context)
    if not h:
        c = l.column(align=True)
        c.enabled = False
        c.label(text="Se placer entre deux dessins")
        c.label(text="du calque choisi.")
        return
    o, k, e = h
    q = read(o, k)
    l.label(text=f"De l'image {k - s.frame_start} à l'image {e - s.frame_start}" if s.ak_frames else f"Images {k} à {e}")
    r = l.row(align=True)
    r.operator("nemo_kit.frames", text="Refaire" if q["step"] else "Calculer (T)", icon="FILE_REFRESH").do = "TWEEN"
    r.operator("nemo_kit.frames", text="", icon="TRASH").do = "UNTWEEN"
    c = l.column()
    c.active = q["step"] > 0
    c.prop(s, "ak_iv_live")
    c.prop(s, "ak_iv_step", text="Un dessin toutes les")
    now = cut_curve(q)
    g = c.grid_flow(columns=2, even_columns=True, align=True)
    for key, name, _c in EASES:
        g.operator("nemo_kit.ease2d", text=name, depress=key == now).kind = key
    if kease_appel.there():
        c.operator("nemo_kit.ease2d", text="Appliquer la courbe de Kease", icon="CHECKMARK" if now == "PTS" else "NONE").kind = "KEASE"
    if now == "PTS":
        c.label(text="Courbe à plusieurs points")
    g = c.column(align=True)
    g.prop(s, "ak_iv_out", slider=True)
    g.prop(s, "ak_iv_in", slider=True)
    c.prop(s, "ak_iv_arc", slider=True)
    c.operator("nemo_kit.pairs", icon="LINKED")


class AK_PT_tween_pop(bpy.types.Panel):
    bl_label = "Intervalles"
    bl_space_type = "DOPESHEET_EDITOR"
    bl_region_type = "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = 13

    def draw(self, context):
        card(self.layout, context)


class _Tween:
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Propriétés"
    bl_label = "Intervalles"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        from . import docking
        return (context.area.type == "VIEW_3D" or docking.here(cls, context)) and in_comp(context.scene) and context.scene.ak_2d and anim2d.drawn(context.object)

    def draw(self, context):
        card(self.layout, context)


AK_PT_tween = type("AK_PT_tween", (_Tween, bpy.types.Panel), {"bl_label": "Intervalles", "bl_idname": "AK_PT_tween"})
AK_PT_tween_3d = type("AK_PT_tween_3d", (_Tween, bpy.types.Panel), {"bl_label": "Intervalles", "bl_idname": "AK_PT_tween_3d", "bl_space_type": "VIEW_3D", "bl_category": reperes.SPACE})


classes = (AK_PT_tween_pop, AK_PT_tween, AK_PT_tween_3d)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
