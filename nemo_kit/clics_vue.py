"""Clics d'After dans la compo : le rectangle qui choisit les calques, et le menu du calque au clic droit"""
import bpy
from . import calques_dessous, nuls_points_ui, reperes_ui
from .outil_actif import current
from .tools import under
from .units import T, comp_view
from .vue_prise import on_plane


class AK_OT_view_box(bpy.types.Operator):
    "Glisser dans le vide : choisir les calques que le rectangle touche. Maj : les ajouter"
    bl_idname = "nemo_kit.view_box"
    bl_label = "Rectangle de sélection"

    @classmethod
    def poll(cls, context):
        return comp_view(context) and context.mode == "OBJECT"

    def invoke(self, context, event):
        if current(context) not in {"SELECT", "ROTATE"} or context.selected_objects and not event.shift:
            return {"PASS_THROUGH"}                     # un calque est dessous : Blender vient de le choisir, le glisser le déplace
        g = context.region
        o = under(context, on_plane(context, event.mouse_prev_press_x - g.x, event.mouse_prev_press_y - g.y)) if event.shift else None
        if o is not None and o.select_get():            # Maj sur un calque : l'ajouter, puis déplacer le tout
            return bpy.ops.nemo_kit.move("INVOKE_DEFAULT", True) and {"FINISHED"}
        bpy.ops.view3d.select_box("INVOKE_DEFAULT", mode="ADD" if event.shift else "SET", wait_for_input=False)
        return {"FINISHED"}


class AK_OT_view_menu(bpy.types.Operator):
    "Clic droit dans la compo : le menu du point ou du calque sous la souris, ou Nouveau dans le vide"
    bl_idname = "nemo_kit.view_menu"
    bl_label = "Menu de la compo"

    @classmethod
    def poll(cls, context):
        return bool(T()) and comp_view(context) and context.mode == "OBJECT"

    def invoke(self, context, event):
        if nuls_points_ui.take(context, event.mouse_region_x, event.mouse_region_y):
            bpy.ops.wm.call_menu(name="AK_MT_nuls_point")
            return {"FINISHED"}
        if reperes_ui.take(context, event.mouse_region_x, event.mouse_region_y):
            bpy.ops.wm.call_menu(name="AK_MT_guide")
            return {"FINISHED"}
        was, at = context.selected_objects, (event.mouse_region_x, event.mouse_region_y)
        active = context.view_layer.objects.active
        if not calques_dessous.tenu(context, *at):
            bpy.ops.view3d.select("EXEC_DEFAULT", location=at, deselect_all=True)
        hit = context.selected_objects
        if hit and hit[0] in was:                       # déjà choisi : le menu agit sur toute la sélection
            for o in was:
                o.select_set(True)
            context.view_layer.objects.active = active if active in was else hit[0]
        context.window_manager.ak_matte_on = ""
        T().redraw()
        bpy.ops.wm.call_menu(name="AK_MT_layer_ici" if hit and calques_dessous.note(context, *at) else "AK_MT_layer" if hit else "AK_MT_new")
        return {"FINISHED"}


classes = AK_OT_view_box, AK_OT_view_menu


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
