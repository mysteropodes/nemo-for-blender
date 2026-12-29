"""L'effet Écriture : son bouton et sa carte"""
import bpy
from bpy.props import IntProperty
from . import ecrire_anim, ecrire_pose as pose, ecrire_table as t, fx, fx_choisis
from .panes import show_controls
from .reperes import T, in_comp


class AK_OT_write(bpy.types.Operator):
    "Le texte s'écrit tout seul à partir de la tête de lecture : chaque lettre, trait après trait, dans l'ordre où la main les fait"
    bl_idname = "nemo_kit.write_text"
    bl_label = "Écrire le texte"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"SKIP_SAVE", "HIDDEN"})     # l'effet est déjà posé : seulement ses clés

    @classmethod
    def poll(cls, context):
        o = context.object
        return in_comp(context.scene) and o is not None and o.type == "FONT"

    def execute(self, context):
        for o in [o for o in context.selected_objects if o.type == "FONT"] or [context.object]:
            i = pose.mine(o)
            if i is None:
                i = fx.add(context, o, t.KIND)
                if i is None:
                    self.report({"WARNING"}, f"{o.name} a déjà {fx.SLOTS} effets")
                    continue
                fx_choisis.used(t.KIND)
            ecrire_anim.write_keys(context, o, i)
        show_controls(context)
        T().redraw()
        return {"FINISHED"}


def draw(c, o, i, shown, lines):
    """La carte de l'effet : le bouton qui pose les clés, puis les réglages"""
    c.operator("nemo_kit.write_text", text="L'écrire", icon="GREASEPENCIL").i = i
    lines(shown)


def register():
    bpy.utils.register_class(AK_OT_write)


def unregister():
    bpy.utils.unregister_class(AK_OT_write)
