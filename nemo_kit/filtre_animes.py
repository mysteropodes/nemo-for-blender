"""« Calques animés seulement » : la timeline ne montre plus que les calques qui ont des clés ou une expression. L'image ne change pas."""
import bpy
from bpy.props import BoolProperty
from . import dossier, maille_calque, rig
from .expr_notes import recs
from .reperes import T, in_comp

FIND = [("Calques animés seulement", "Show Animated Layers, filtrer la timeline, clés, keyframes, masquer les autres", "nemo_kit.only_animated", {}, 0)]


def bouge(x):
    """Ce calque, ou ce dossier pour lui-même, a-t-il des clés ou une expression ?"""
    o = dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x
    if o is None:
        return False
    os_ = maille_calque.armature(o)                     # une image pliée par des os, un tracé tenu par des pins : leurs clés sont les siennes
    return any(T().animated(q) or any(r.get("on") for r in recs(q).values()) for q in (o, *([os_] if os_ else ()), *rig.pins(o)))


def allume(scene):
    return bool(getattr(scene, "ak_anim_only", False))


def garde(scene):
    """La question que la liste pose à chaque calque : le montrer ?"""
    return bouge if allume(scene) else lambda _x: True


def _change(_scene, context):
    if T() and context.scene:
        context.scene.ak_defile = 0
        T().redraw()


class AK_OT_only_animated(bpy.types.Operator):
    "Ne montrer dans la timeline que les calques qui ont des clés ou une expression, ou les remontrer tous"
    bl_idname = "nemo_kit.only_animated"
    bl_label = "Calques animés seulement"

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        context.scene.ak_anim_only = not context.scene.ak_anim_only
        return {"FINISHED"}


def dans_menu(l, scene):
    l.operator("nemo_kit.only_animated", icon="CHECKMARK" if allume(scene) else "BLANK1")


def bouton(l, scene):
    """Dans la barre de la timeline tant que le filtre est allumé : on voit pourquoi des calques manquent, un clic les ramène"""
    if allume(scene):
        l.prop(scene, "ak_anim_only", text="", icon="KEYFRAME_HLT")


def register():
    bpy.types.Scene.ak_anim_only = BoolProperty(name="Calques animés seulement", description="La timeline ne montre que les calques qui ont des clés ou une expression", update=_change)
    bpy.utils.register_class(AK_OT_only_animated)


def unregister():
    bpy.utils.unregister_class(AK_OT_only_animated)
    del bpy.types.Scene.ak_anim_only
