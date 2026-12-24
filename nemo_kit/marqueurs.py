"""Marqueurs de la timeline : les colorer, les copier, les supprimer, et le clic droit sur les deux bandes du haut"""
import bpy
from bpy.props import FloatVectorProperty, IntProperty
from . import marques, marques_calque_ui, tl_data, tl_gestes
from .marques import picked
from .menus import LABELS
from .reperes import T, in_comp


class _Un:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def execute(self, context):
        n = self.do(context.scene)
        T().redraw()
        return {"FINISHED"} if n else {"CANCELLED"}


class AK_OT_marker_tint(_Un, bpy.types.Operator):
    "Donner cette couleur aux marqueurs choisis"
    bl_idname, bl_label = "nemo_kit.marker_tint", "Couleur du marqueur"
    index: IntProperty(min=-1, max=15, default=-1)

    def do(self, scene):
        L = picked(scene)
        for m in L:
            marques.give(scene, m, tl_data.tint(self.index) if self.index >= 0 else None)
        return len(L)


class AK_OT_marker_color(_Un, bpy.types.Operator):
    "Choisir librement la couleur des marqueurs choisis"
    bl_idname, bl_label = "nemo_kit.marker_color", "Couleur du marqueur"
    color: FloatVectorProperty(name="Couleur", subtype="COLOR_GAMMA", size=3, min=0, max=1, default=(.9, .7, .3))

    def invoke(self, context, event):
        L = picked(context.scene)
        if not L:
            return {"CANCELLED"}
        self.color = marques.tint(context.scene, L[0]) or self.color
        return context.window_manager.invoke_props_dialog(self, width=240)

    def draw(self, context):
        self.layout.template_color_picker(self, "color", value_slider=True)
        self.layout.prop(self, "color", text="")

    def do(self, scene):
        L = picked(scene)
        for m in L:
            marques.give(scene, m, self.color)
        return len(L)


class AK_OT_marker_copy(_Un, bpy.types.Operator):
    "Copier les marqueurs choisis, avec leur couleur"
    bl_idname, bl_label = "nemo_kit.marker_copy", "Copier les marqueurs"
    bl_options = {"REGISTER"}

    def do(self, scene):
        return marques.copy(scene)


class AK_OT_marker_paste(_Un, bpy.types.Operator):
    "Coller les marqueurs copiés : le premier arrive à la tête de lecture"
    bl_idname, bl_label = "nemo_kit.marker_paste", "Coller les marqueurs"

    @classmethod
    def poll(cls, context):
        return bool(marques.held) and in_comp(context.scene)

    def do(self, scene):
        return marques.paste(scene, scene.frame_current)


class AK_OT_marker_drop(_Un, bpy.types.Operator):
    "Supprimer les marqueurs choisis"
    bl_idname, bl_label = "nemo_kit.marker_drop", "Supprimer les marqueurs"

    def do(self, scene):
        L = picked(scene)
        for m in L:
            scene.timeline_markers.remove(m)
        marques.sweep(scene)
        return len(L)


# ---------------------------------------------------------------- clic droit
class AK_MT_marker_tint(bpy.types.Menu):
    bl_label = "Couleur"

    def draw(self, context):
        l = self.layout
        l.operator("nemo_kit.marker_tint", text="Aucune", icon="BLANK1").index = -1
        for i, n in enumerate(LABELS):
            l.operator("nemo_kit.marker_tint", text=n, icon_value=T().label_icon(i)).index = i
        l.separator()
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.marker_color", text="Autre couleur…")


class AK_MT_marker(bpy.types.Menu):
    "Clic droit sur la bande des marqueurs"
    bl_label = "Marqueurs"

    def draw(self, context):
        l, L = self.layout, picked(context.scene)
        if L:
            l.menu("AK_MT_marker_tint", icon="COLOR")
            l.operator_context = "INVOKE_DEFAULT"
            if len(L) == 1:
                l.operator("nemo_kit.marker_name", text="Nommer le marqueur…").marker = L[0].name
            l.operator_context = "EXEC_DEFAULT"
            l.operator("nemo_kit.marker_copy", text="Copier")
        l.operator_context = "EXEC_DEFAULT"
        l.operator("nemo_kit.marker_paste", text="Coller à la tête de lecture")
        if L:
            l.operator("nemo_kit.marker_drop", text="Supprimer")
        l.separator()
        l.operator("nemo_kit.marker", text="Ajouter un marqueur à la tête de lecture")
        l.operator("nemo_kit.markers_clear", text="Supprimer tous les marqueurs")
        l.separator()
        l.operator("nemo_kit.tempo_marks").every = "BAR"
        l.operator("nemo_kit.tempo_show", text="Tempo de la musique…")


def menu(context, event):
    """Clic droit sur les bandes du haut. Rend vrai s'il a servi"""
    z = tl_gestes.on_band(context, event.mouse_region_x, event.mouse_region_y)
    if z is None:                                       # plus bas, sur une barre : le marqueur d'un calque
        return marques_calque_ui.menu(context, event)
    if z[0] == "WORK":
        if context.scene.use_preview_range:
            bpy.ops.wm.call_menu(name="AK_MT_work")
        return context.scene.use_preview_range
    if z[1] is not None and not z[1].select:            # un marqueur pas encore choisi le devient, seul
        for m in context.scene.timeline_markers:
            m.select = m == z[1]
    elif z[1] is None:
        for m in context.scene.timeline_markers:
            m.select = False
    T().redraw()
    bpy.ops.wm.call_menu(name="AK_MT_marker")
    return True


classes = (AK_OT_marker_tint, AK_OT_marker_color, AK_OT_marker_copy, AK_OT_marker_paste, AK_OT_marker_drop, AK_MT_marker_tint, AK_MT_marker)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
