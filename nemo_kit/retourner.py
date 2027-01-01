"""Retourner un calque à l'horizontale ou à la verticale, autour de son point d'ancrage. Toutes les clés d'échelle suivent : le mouvement reste le même, en miroir"""
import bpy
from bpy.props import EnumProperty
from . import expr_notes, hors_saisie, liens_lus
from .reperes import T
from .tl_ops_base import free

SENS = (("X", "Retourner horizontalement"), ("Y", "Retourner verticalement"))


def retourne(o, i):
    """i : 0 pour X, 1 pour Y → faux si une expression ou un lien commande l'échelle"""
    if expr_notes.on(o, "scale") or liens_lus.drivers(o, "scale"):
        return False
    lie, o.ak_scale_free = o.ak_scale_free, True        # échelle liée : Y aurait suivi X
    s = o.scale.copy()
    s[i] = -s[i]
    o.scale = s
    o.ak_scale_free = lie
    for fc in T().curves_for(o, "scale", i):
        for k in fc.keyframe_points:
            H = k.handle_left[1], k.handle_right[1]
            k.co.y = -k.co.y
            k.handle_left[1], k.handle_right[1] = -H[0], -H[1]
        fc.update()
    o.update_tag()
    return True


@hors_saisie.finit()
class AK_OT_layer_flip(bpy.types.Operator):
    "Retourner les calques choisis en miroir, autour de leur point d'ancrage"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_flip", "Retourner le calque", {"REGISTER", "UNDO"}
    axe: EnumProperty(name="Sens", items=[(k, n, "") for k, n in SENS])

    @classmethod
    def poll(cls, context):
        return hors_saisie.libre(context) and bool(context.selected_objects)

    def execute(self, context):
        L = [o for o in free(context, T().picked_layers(context)) if o.type not in {"CAMERA", "LIGHT", "SPEAKER"}]
        non = [o.name for o in L if not retourne(o, "XY".index(self.axe))]
        if non:
            self.report({"WARNING"}, f"L'échelle de {', '.join(non)} est commandée par une expression ou un lien : elle n'a pas changé")
        T().redraw()
        return {"FINISHED"} if len(non) < len(L) else {"CANCELLED"}


FIND = [(n, "Flip Horizontal, Flip Vertical, miroir, symétrie, inverser", "nemo_kit.layer_flip", {"axe": k}, 0) for k, n in SENS]


def in_menu(l):
    for k, n in SENS:
        l.operator("nemo_kit.layer_flip", text=n).axe = k


def register():
    bpy.utils.register_class(AK_OT_layer_flip)


def unregister():
    bpy.utils.unregister_class(AK_OT_layer_flip)
