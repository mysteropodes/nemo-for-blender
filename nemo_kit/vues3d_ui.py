"""Changer de vue 3D : le menu de la barre sous la compo et de chaque viewer, et tourner la vue principale à la souris"""
import bpy
from bpy.props import EnumProperty, StringProperty
from . import espace, viewer, voir, voir_barre, vues3d
from .comp import PX
from .reperes import in_comp
from .vue_prise import grandeur


def ici(context, k=""):
    """La vue montrée : celle du viewer k, ou celle de la vue principale"""
    if k:
        return voir.viewer(k).vue
    r3 = viewer.window(context)[2]
    if r3 is None or r3.view_perspective == "CAMERA":
        return "CAMERA"
    return vues3d.nom(r3.view_rotation, r3.view_perspective == "PERSP")


def va(context, k):
    """La vue principale passe à cette vue 3D ; la compo y garde sa taille"""
    a, reg, r3 = viewer.window(context)
    k0 = viewer.percent(context, reg, r3) / 100 or grandeur(reg, r3) / PX
    if k == "CAMERA":
        r3.view_perspective = "CAMERA"
    else:
        r3.view_perspective = "PERSP" if vues3d.libre(k) else "ORTHO"
        r3.view_rotation, r3.view_location, r3.view_distance = vues3d.angle(k), (0, 0, 0), 10
        n = grandeur(reg, r3) / PX
        if n and k0:
            r3.view_distance *= n / k0
    for r in a.regions:
        r.tag_redraw()


class AK_MT_vues3d(bpy.types.Menu):
    bl_idname = "AK_MT_vues3d"
    bl_label = "Vue 3D"

    def draw(self, context):
        k, l = voir.nom_de(context.area), self.layout
        la = ici(context, k)
        for i, n in vues3d.VUES:
            if i in {"FACE", "LIBRE1"}:
                l.separator()
            o = l.operator("nemo_kit.vue3d", text=n, icon="CHECKMARK" if i == la else "BLANK1")
            o.vue, o.nom = i, k


class AK_OT_vue3d(bpy.types.Operator):
    "Regarder la compo par sa caméra, de face, de côté, de dessus, ou librement. Alt+tirer tourne une vue libre. Le rendu passe toujours par la caméra"
    bl_idname = "nemo_kit.vue3d"
    bl_label = "Vue 3D"
    vue: EnumProperty(items=[(*q, "") for q in vues3d.VUES])
    nom: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and viewer.window(context)[0] is not None

    def execute(self, context):
        if self.nom:
            voir.viewer(self.nom).vue = self.vue
            voir.note()
            voir_barre.redessine(self.nom)
        else:
            va(context, self.vue)
        return {"FINISHED"}


class AK_OT_vue3d_tour(bpy.types.Operator):
    "Alt+tirer : tourner autour de la compo"
    bl_idname = "nemo_kit.vue3d_tour"
    bl_label = "Tourner autour de la compo"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        r3 = context.region_data
        return in_comp(context.scene) and r3 is not None and r3.view_perspective != "CAMERA" and not espace.active(context)

    def invoke(self, context, event):
        context.region_data.view_perspective = "PERSP"  # une face ne se tourne pas : elle devient une vue libre
        return bpy.ops.nemo_kit.tour("INVOKE_DEFAULT") and {"FINISHED"}


FIND = [(n, "Vue 3D, 3D view, custom view, active camera, front, left, top, back, right, bottom, " + i.lower(), "nemo_kit.vue3d", {"vue": i}, 0) for i, n in vues3d.VUES]
classes = AK_MT_vues3d, AK_OT_vue3d, AK_OT_vue3d_tour


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
