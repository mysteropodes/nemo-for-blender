"""La commande « Défaire la précomposition » ; ce qu'elle fait est dans unprecomp.py"""
import bpy
from . import comp_lu, dossiers_lus, dossier, unprecomp
from .reperes import T, in_comp


def picked(context):
    """Les contrôles des compos posées choisies"""
    return [k for k in map(dossier.ctl, dossiers_lus.picked(context)) if comp_lu.comp_of(k)]


class AK_OT_unprecompose(bpy.types.Operator):
    "Sort les calques de la compo posée et les remet ici, à la même place et au même moment. La compo d'origine reste dans le projet"
    bl_idname = "nemo_kit.unprecompose"
    bl_label = "Défaire la précomposition"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        L = picked(context)
        if not L:
            self.report({"INFO"}, "Choisir d'abord une compo posée")
            return {"CANCELLED"}
        if not unprecomp.run(context, L, self.report):
            return {"CANCELLED"}
        return {"FINISHED"}


FIND = [("Défaire la précomposition", "Un-precompose, unprecompose, décomposer, sortir les calques d'une compo, éclater, Cmd+Maj+G", "nemo_kit.unprecompose", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_unprecompose)


def unregister():
    bpy.utils.unregister_class(AK_OT_unprecompose)
