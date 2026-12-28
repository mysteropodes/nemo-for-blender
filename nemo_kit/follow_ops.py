"""Attacher un calque à un tracé : les commandes"""
import bpy
from bpy.props import EnumProperty
from . import fx, fx_pile, panes
from .comp import PX
from .follow import _targets
from .reperes import T, in_comp


class AK_OT_attach(bpy.types.Operator):
    "Attacher un calque au bout de ce tracé : il le suit quand il se dessine, tourné dans le sens du chemin"
    bl_idname = "nemo_kit.attach"
    bl_label = "Attacher au tracé"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "to"
    where: EnumProperty(name="Où", items=[("1", "À la fin", ""), ("0", "Au début", ""), ("2", "À une position", "")])
    new: EnumProperty(items=[("NONE", "Un calque de la compo", ""), ("ARROW", "Nouvelle flèche", ""), ("DOT", "Nouveau point", "")])
    to: EnumProperty(name="Calque", items=_targets)

    @classmethod
    def poll(cls, context):
        o = context.object
        return in_comp(context.scene) and context.mode == "OBJECT" and o is not None and o.type == "CURVE" and bool(o.get("ak_calque"))

    def invoke(self, context, event):
        if self.new != "NONE":
            return self.execute(context)
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        x = context.object
        o = tip(context, x, self.new) if self.new != "NONE" else bpy.data.objects.get(self.to)
        if o is None:
            return {"CANCELLED"}
        if not attach(context, o, x, int(self.where)):
            self.report({"WARNING"}, "Ce calque ne peut pas suivre ce tracé")
            return {"CANCELLED"}
        T().pick(context, [o])
        panes.show_controls(context)
        return {"FINISHED"}


class AK_OT_attach_to(bpy.types.Operator):
    "Les calques choisis suivent le tracé du calque actif, au bout qui se dessine"
    bl_idname = "nemo_kit.attach_to"
    bl_label = "Attacher la sélection au tracé actif"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return AK_OT_attach.poll(context) and len(context.selected_objects) > 1

    def execute(self, context):
        x = context.object
        n = sum(attach(context, o, x) for o in context.selected_objects if o != x and fx_pile.fits(o, "follow"))
        if not n:
            self.report({"WARNING"}, "Aucun de ces calques ne peut suivre ce tracé")
            return {"CANCELLED"}
        return {"FINISHED"}


def tip(context, x, kind):
    """Une flèche ou un point à la taille et à la couleur du trait. La flèche pointe vers la droite : le sens du chemin"""
    from . import tools
    from .pen_points import write
    from mathutils import Vector
    i = next((i for i, k, _on in fx_pile.stack(x) if k == "stroke"), None)
    w = max(x.get(fx_pile.prop(i, "largeur"), 8), 3) / PX if i else .1
    col = tuple(x[fx_pile.prop(i, "couleur")]) if i else None
    o = tools.new_shape(context, "ELLIPSE")
    if kind == "DOT":
        o.data.splines.clear()
        tools.write_shape(o.data, "ELLIPSE", w * 2.4, w * 2.4)
    else:
        P = [Vector((w * 2.2, 0, 0)), Vector((-w * 1.4, w * 1.9, 0)), Vector((-w * .7, 0, 0)), Vector((-w * 1.4, -w * 1.9, 0))]
        write(o.data, [{"closed": True, "pts": [[p.copy(), p.copy(), p.copy(), False] for p in P]}])
    o.data.name = o.name = "Point" if kind == "DOT" else "Flèche"
    from .script_reperes import paint
    if col:
        paint(o, col)
    return o


def attach(context, o, x, where=1):
    """Pose « Suivre un tracé » sur o. Sa position repart de zéro : elle devient un écart par rapport au tracé"""
    if not fx_pile.able(o, "follow", x):
        return False
    st = fx_pile.stack(o)
    i = next((i for i, k, _on in st if k == "follow"), None) or fx.add(context, o, "follow")
    if i is None:
        return False
    o[fx_pile.prop(i, "trace")], o[fx_pile.prop(i, "ou")] = x, float(where)
    if not T().curves_for(o, "location"):
        o["ak_avant"] = list(o.location)
        o.location = (0, 0, o.location.z)
    fx.rebuild(o)
    return True


classes = (AK_OT_attach, AK_OT_attach_to)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
