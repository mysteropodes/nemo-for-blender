"""Corriger une compo faite avec une version plus ancienne. Elle garde son image tant qu'on ne le demande pas : un film déjà rendu doit pouvoir ressortir pareil.
Ce que change la correction : un calque d'effets agit dès sa première image à l'export, un export transparent ne fonce plus ses bords, et une compo à plat s'exporte plus vite."""
import bpy
from . import finesse, fx_comp
from .reperes import backstage, in_comp


def ancienne(s):
    """Cette compo se rend-elle encore comme dans une version d'avant ?"""
    return in_comp(s) and not backstage(s) and s.library is None and not finesse.juste(s)


def corrige(s):
    s[finesse.MARQUE] = finesse.JUSTE
    if fx_comp.ours(s):
        fx_comp.build(s)


class AK_OT_comp_correct(bpy.types.Operator):
    """Cette compo vient d'une version plus ancienne et garde son image d'alors. La corriger : ses calques d'effets agissent à l'image près dans un export, un export transparent ne fonce plus ses bords, et l'export est plus rapide. L'image peut changer un peu"""
    bl_idname = "nemo_kit.comp_correct"
    bl_label = "Corriger le rendu de cette compo"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return ancienne(context.scene)

    def execute(self, context):
        corrige(context.scene)
        self.report({"INFO"}, "Compo corrigée. Annuler lui rend son image d'avant")
        return {"FINISHED"}


def ligne(lay, s):
    """Le bouton, dans les réglages d'une compo ancienne seulement"""
    if ancienne(s):
        lay.operator("nemo_kit.comp_correct", icon="FILE_REFRESH")


FIND = [("Corriger le rendu de cette compo", "ancien projet, vieille compo, mettre à jour, bords foncés, transparent, calque d'effets en retard, update comp, legacy", "nemo_kit.comp_correct", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_comp_correct)


def unregister():
    bpy.utils.unregister_class(AK_OT_comp_correct)
