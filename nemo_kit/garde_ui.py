"""L'interrupteur « Garder la transparence du dessous », dans le menu Calque, au clic droit et dans les Propriétés"""
import bpy
from .garde_dessous import change, on
from .reperes import T, in_comp


def blended(context, objs=None):
    """Ce qui porte le mode de fusion des calques choisis : une matière, ou le dossier"""
    from .precomp import folder, is_ctl
    L = objs or [context.object, *(o for o in context.selected_objects if o != context.object)]
    out = [folder(o, context.scene) if is_ctl(o) else o.active_material if o.get("ak_calque") else None for o in L if o]
    return [x for x in dict.fromkeys(out) if x]


class AK_OT_keep_alpha(bpy.types.Operator):
    "Le calque ne se voit que là où il y a déjà une image sous lui"
    bl_idname, bl_label, bl_options = "nemo_kit.keep_alpha", "Garder la transparence du dessous", {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and bool(blended(context))

    def execute(self, context):
        L = blended(context)
        oui = not all(map(on, L))
        for x in L:
            change(x, oui)
        self.report({"INFO"}, "Transparence du dessous gardée" if oui else "Transparence du dessous ignorée")
        if T():
            T().redraw()
        return {"FINISHED"}


def ligne(l, context, L):
    """La case, dans un menu ou dans les Propriétés"""
    l.operator("nemo_kit.keep_alpha", icon="CHECKBOX_HLT" if L and all(map(on, L)) else "CHECKBOX_DEHLT")


FIND = [("Garder la transparence du dessous", "Preserve Underlying Transparency, T, transparence sous-jacente, écrêter, clipping mask", "nemo_kit.keep_alpha", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_keep_alpha)


def unregister():
    bpy.utils.unregister_class(AK_OT_keep_alpha)
