"""Copier une expression sans sa valeur ni ses clés, pour la coller sur d'autres calques"""
import bpy
from bpy.props import StringProperty
from . import expr_notes, fx_clip, press
from .reperes import T, in_comp


def portees(context):
    """[(calque, propriété, composante)] : celles des propriétés choisies, sinon toutes celles du calque actif qui savent se coller ailleurs"""
    G = context.scene.objects
    L = [(G[q[1]], q[2], q[3]) for q in fx_clip.chosen(context) if q[0] == "PROP"]
    o = context.object
    if not L and o is not None and o.select_get():
        L = [(o, p, None) for p in expr_notes.recs(o) if fx_clip.able(o, p)]
    return [q for q in L if expr_notes.rec(q[0], q[1])]


def copie(context, L):
    from .svg2d import copied
    copied(context)                                     # un SVG copié avant ne doit plus passer devant
    fps = context.scene.render.fps / context.scene.render.fps_base
    fx_clip.held.clear()
    fx_clip.held.update(scene=context.scene.name, link=False, what="PROP", L=[{**fx_clip.read_prop(o, p, ci, 0.0, fps), "keys": [], "v": None} for o, p, ci in L])
    press._held.update(what="CLIP")


class AK_OT_expr_copy(bpy.types.Operator):
    "Copier seulement l'expression : collée ailleurs, elle laisse la valeur et les clés du calque"
    bl_idname, bl_label = "nemo_kit.expr_copy", "Copier l'expression seulement"
    name: StringProperty(options={"SKIP_SAVE"})
    path: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        o = context.scene.objects.get(self.name) if self.name else None
        L = [(o, self.path, None)] if o is not None and expr_notes.rec(o, self.path) else [] if self.name else portees(context)
        if not L:
            self.report({"INFO"}, "Choisir d'abord une propriété qui a une expression")
            return {"CANCELLED"}
        copie(context, L)
        self.report({"INFO"}, "Expression copiée" if len(L) == 1 else f"{len(L)} expressions copiées")
        return {"FINISHED"}


FIND = [("Copier l'expression seulement", "Copy Expression Only, copier sans la valeur, dupliquer une expression", "nemo_kit.expr_copy", {}, 0)]


def _ligne(self, context):
    """Au clic droit sur une propriété de la timeline"""
    if portees(context):
        self.layout.operator("nemo_kit.expr_copy")


def _champ(self, _context):
    from .expr_field import aim
    o = bpy.data.objects.get(aim[0])
    if o is not None and expr_notes.rec(o, aim[1]) and fx_clip.able(o, aim[1]):
        q = self.layout.operator("nemo_kit.expr_copy")
        q.name, q.path = aim


MENUS = ("AK_MT_expr_field", _champ), ("AK_MT_fx_row", _ligne)


def register():
    bpy.utils.register_class(AK_OT_expr_copy)
    for m, f in MENUS:
        getattr(bpy.types, m).append(f)


def unregister():
    for m, f in MENUS:
        getattr(bpy.types, m).remove(f)
    bpy.utils.unregister_class(AK_OT_expr_copy)
