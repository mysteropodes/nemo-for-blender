"""Modifier un repère au clic droit : sa place, en pixels ou en pourcentage, son sens et sa couleur. En poser un à une place précise"""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty
from . import reperes_compo as R, rulers
from .reperes import T, in_comp
from .style import rgb

UNDO = {"REGISTER", "UNDO"}


def hexa(c):
    return "".join(f"{round(max(0, min(1, v)) * 255):02X}" for v in c[:3])


class AK_OT_guide_edit(bpy.types.Operator):
    "Placer un repère au pixel près, ou en pourcentage de la compo : il garde alors sa place si la compo change de taille"
    bl_idname = "nemo_kit.guide_edit"
    bl_label = "Repère"
    bl_options = UNDO
    index: IntProperty(default=-1, options={"HIDDEN", "SKIP_SAVE"})       # -1 : un nouveau
    axis: EnumProperty(name="Sens", items=[("x", "Vertical", "Une ligne de haut en bas"), ("y", "Horizontal", "Une ligne de gauche à droite")])
    unit: EnumProperty(name="Unité", items=[("PX", "Pixels", "Toujours au même pixel"), ("PC", "%", "En pourcentage de la compo")])
    px: FloatProperty(name="Place", default=0, soft_min=0, soft_max=8192, step=100, precision=1)
    percent: FloatProperty(name="Place", default=50, soft_min=0, soft_max=100, step=100, precision=2)
    color: FloatVectorProperty(name="Couleur", subtype="COLOR_GAMMA", size=3, min=0, max=1, default=rgb(R.BLEU)[:3])
    every: BoolProperty(name="Cette couleur pour tous", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def invoke(self, context, _event):
        s, L = context.scene, R.tous(context.scene)
        if 0 <= self.index < len(L):
            q = L[self.index]
            self.axis, self.unit, self.color = q["axe"], "PX" if q["pc"] is None else "PC", rgb(q["couleur"])[:3]
            self.px, self.percent = q["px"], q["pc"] if q["pc"] is not None else q["px"] / R.cote(s, q["axe"]) * 100
        else:
            self.px = R.cote(s, self.axis) / 2
        return context.window_manager.invoke_props_dialog(self, width=260, title="Modifier le repère" if self.index >= 0 else "Nouveau repère", confirm_text="OK")

    def draw(self, _context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.row().prop(self, "axis", expand=True)
        l.row().prop(self, "unit", expand=True)
        l.prop(self, "px" if self.unit == "PX" else "percent")
        l.prop(self, "color")
        l.prop(self, "every")

    def execute(self, context):
        s = context.scene
        L, c = R.tous(s), hexa(self.color)
        p = None if self.unit == "PX" else round(self.percent, 2)
        v = round(self.px, 1)
        q = R.neuf(self.axis, (int(v) if v == int(v) else v) if p is None else R.place(s, self.axis, p), p, c)
        if 0 <= self.index < len(L):
            L[self.index] = q
        else:
            L.append(q)
        if self.every:
            L = [{**x, "couleur": c} for x in L]
        R.garde(s, L)
        s.ak_show_guides = True
        T().redraw()
        return {"FINISHED"}


class AK_OT_guide_drop(bpy.types.Operator):
    "Enlève ce repère. Le rapporter sur la règle marche aussi"
    bl_idname = "nemo_kit.guide_drop"
    bl_label = "Supprimer le repère"
    bl_options = UNDO
    index: IntProperty(options={"HIDDEN"})

    def execute(self, context):
        L = R.tous(context.scene)
        if not 0 <= self.index < len(L):
            return {"CANCELLED"}
        del L[self.index]
        R.garde(context.scene, L)
        T().redraw()
        return {"FINISHED"}


_pris = [0]


def take(context, mx, my):
    """Un clic droit sur un repère ? Son menu parlera de lui"""
    h = rulers.hit(context, mx, my)
    if not h or h[0] != "GUIDE":
        return False
    _pris[0] = h[1]
    return True


class AK_MT_guide(bpy.types.Menu):
    bl_label = "Repère"

    def draw(self, context):
        l, L = self.layout, R.tous(context.scene)
        if not 0 <= _pris[0] < len(L):
            return
        l.operator_context = "INVOKE_DEFAULT"
        l.label(text=R.dit(L[_pris[0]]), translate=False)
        l.operator("nemo_kit.guide_edit", text="Modifier le repère…").index = _pris[0]
        l.operator("nemo_kit.guide_drop", icon="TRASH").index = _pris[0]
        l.separator()
        l.operator("nemo_kit.guide_edit", text="Nouveau repère…").index = -1
        l.operator("nemo_kit.rulers", text="Verrouiller les repères").do = "LOCK"


FIND = [("Nouveau repère…", "New guide, ligne, règle, pourcentage, percent, repère en couleur, guide color", "nemo_kit.guide_edit", {}, 0)]
classes = (AK_OT_guide_edit, AK_OT_guide_drop, AK_MT_guide)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
