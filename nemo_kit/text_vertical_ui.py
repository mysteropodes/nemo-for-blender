"""Texte vertical : la commande, et son bouton dans le volet Texte"""
import bpy
from . import fx, fx_pile
from .reperes import T, in_comp
from .text_vertical import KIND, mine


class AK_OT_text_vertical(bpy.types.Operator):
    "Écrit ce texte de haut en bas, une colonne par ligne. Un second clic le remet à l'horizontale"
    bl_idname = "nemo_kit.text_vertical"
    bl_label = "Texte vertical"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        o = context.object
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT" and o is not None and o.type == "FONT" and bool(o.get("ak_calque"))

    def execute(self, context):
        lead = context.object
        want = mine(lead) is None
        for o in {lead, *context.selected_objects}:
            if o.type != "FONT" or not o.get("ak_calque") or (mine(o) is None) != want:
                continue
            if want:
                if fx.add(context, o, KIND) is None:
                    self.report({"WARNING"}, f"{o.name} a déjà {fx.SLOTS} effets")
                    continue
            else:
                i = mine(o)[0]
                fx.drop(o, i)
                fx.save(o, [s for s in fx_pile.stack(o) if s[0] != i])
            fx.rebuild(o)
        T().redraw()
        return {"FINISHED"}


def button(l, context):
    """Dans le volet Texte"""
    l.operator("nemo_kit.text_vertical", text="Vertical", icon="SORT_ASC", depress=mine(context.object) is not None)


FIND = [("Texte vertical", "Vertical Type, texte de haut en bas, colonne, japonais, chinois, enseigne", "nemo_kit.text_vertical", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_text_vertical)


def unregister():
    bpy.utils.unregister_class(AK_OT_text_vertical)
