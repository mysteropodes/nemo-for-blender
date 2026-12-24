"""Texte sur un tracé : commandes et volet"""
import bpy
from bpy.props import EnumProperty
from . import fx, fx_pile, text_range_ui
from .reperes import T, in_comp
from .text_path import KIND, SPEC, SWITCHES, _shapes, mine
from .text_suivi import attach


class AK_OT_text_path(bpy.types.Operator):
    "Poser ce texte sur une forme ou un masque de la composition. Le texte suit le tracé, même animé ; pour le déplacer, déplacer le tracé"
    bl_idname = "nemo_kit.text_path"
    bl_label = "Tracé du texte"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "to"
    to: EnumProperty(name="Tracé", items=_shapes)

    @classmethod
    def poll(cls, context):
        o = context.object
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT" and o is not None and o.type == "FONT" and bool(o.get("ak_calque"))

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        x = None if self.to == "NONE" else bpy.data.objects.get(self.to)
        L = [o for o in {context.object, *context.selected_objects} if o.type == "FONT" and o.get("ak_calque")]
        if not all([attach(context, o, x) for o in L]):
            self.report({"WARNING"}, "Ce texte ne peut pas suivre ce tracé")
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


class AK_OT_text_path_set(bpy.types.Operator):
    "Options de tracé"
    bl_idname = "nemo_kit.text_path_set"
    bl_label = "Options de tracé"
    bl_options = {"REGISTER", "UNDO"}
    key: EnumProperty(items=[("c_inverse", "Inverser le tracé", "Le texte part dans l'autre sens et passe de l'autre côté : dedans pour un tracé fermé"), ("c_perp", "Perpendiculaire au tracé", "Chaque lettre tourne avec le tracé ; sinon elle reste droite"),
                             ("c_force", "Forcer l'alignement", "Étale les lettres d'une marge à l'autre")])

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["key"].enum_items[p.key].description

    def execute(self, context):
        o = context.object
        q = mine(o) if o else None
        if not q:
            return {"CANCELLED"}
        fx.set_param(o, q[0], SPEC[self.key], 0.0 if o.get(fx_pile.prop(q[0], self.key), 0) > .5 else 1.0)
        return {"FINISHED"}


def draw(self, context):
    o, l, t = context.object, self.layout, T()
    if o is None or o.type != "FONT" or not o.select_get():
        c = l.column()
        c.enabled = False
        c.label(text="Sélectionner un calque texte")
        return
    q = mine(o)
    x = o.get(fx_pile.prop(q[0], "c_trace")) if q else None
    r = l.row(align=True)
    s = r.split(factor=.38, align=True)
    s.label(text="Tracé")
    s.operator("nemo_kit.text_path", text=x.name if x else "Aucun", icon="CURVE_BEZCURVE", translate=False)
    if not q:
        return
    b = r.operator("nemo_kit.fx_edit", text="", icon="HIDE_OFF" if q[1] else "HIDE_ON", emboss=False)
    b.do, b.i = "TOGGLE", q[0]
    b = r.operator("nemo_kit.fx_edit", text="", icon="X", emboss=False)
    b.do, b.i = "REMOVE", q[0]
    c = l.column(align=True)
    c.active = q[1] and x is not None
    for k in SWITCHES:
        on = o.get(fx_pile.prop(q[0], k), 0) > .5
        r = c.row(align=True)
        r.alignment = "LEFT"
        r.operator("nemo_kit.text_path_set", text=SPEC[k][1], icon="CHECKBOX_HLT" if on else "CHECKBOX_DEHLT", emboss=False).key = k
    c.separator()
    for k in ("c_debut", "c_fin"):
        text_range_ui.slider(c, o, q[0], SPEC[k], t, kind=KIND)
    if x is not None:
        l.label(text="Pour déplacer le texte, déplacer son tracé", icon="INFO")
    if x is not None and len(x.data.splines) > 1:
        l.label(text="Seul le premier tracé de cette forme sert", icon="INFO")


class AK_PT_text_path(text_range_ui._Text):
    bl_label = "Options de tracé"
    bl_order = 22
    draw = draw


classes = (AK_OT_text_path, AK_OT_text_path_set, *text_range_ui._both(AK_PT_text_path))


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
