"""L'effet Soulignement : son bouton, le choix de l'allure, le trait qui se dessine ou s'efface, et ses groupes de réglages"""
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty
from . import boite_ui, fx, fx_choisis, fx_groupes_ui, fx_pile, lettres_choisies as choisies, souligne_anim, souligne_pose as pose, souligne_table as t
from .fx_cartes import blank
from .panes import show_controls
from .reperes import T, in_comp


def here(context, i):
    o = context.object
    return o if o and i in pose.lines(o) else None


class AK_OT_underline(bpy.types.Operator):
    "Souligner ce texte : le trait s'écarte des jambages et suit les mots. Pendant l'écriture : seulement les mots ou les lettres choisis"
    bl_idname = "nemo_kit.underline"
    bl_label = "Souligner"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"SKIP_SAVE", "HIDDEN"})     # un soulignement déjà posé : seulement changer ses mots

    @classmethod
    def poll(cls, context):
        o = context.object
        return in_comp(context.scene) and o is not None and o.type == "FONT"

    def execute(self, context):
        for o in [o for o in context.selected_objects if o.type == "FONT"] or [context.object]:
            aim = boite_ui.picked(context, o)
            i = self.i if self.i and here(context, self.i) else fx.add(context, o, t.KIND)
            if i is None:
                self.report({"WARNING"}, f"{o.name} a déjà {fx.SLOTS} effets")
                continue
            if aim:
                o[fx_pile.prop(i, "par")], o[fx_pile.prop(i, "lesquels")] = 2.0 if aim[0] == 3 else 0.0, aim[1]
            fx.rebuild(o)
        if not self.i:
            fx_choisis.used(t.KIND)
        show_controls(context)
        T().redraw()
        return {"FINISHED"}


class AK_OT_underline_look(bpy.types.Operator):
    "Changer l'allure du trait. Les mots, la couleur et l'animation restent"
    bl_idname = "nemo_kit.underline_look"
    bl_label = "Allure du soulignement"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"HIDDEN"})
    look: EnumProperty(name="Allure", items=[(k, v[0], "") for k, v in t.LOOKS.items()])

    def execute(self, context):
        o = here(context, self.i)
        if o is None:
            return {"CANCELLED"}
        pose.dress(o, self.i, self.look, {c.data_path for c in T().curves_of(o)})
        fx.rebuild(o)
        T().redraw()
        return {"FINISHED"}


class AK_OT_underline_trace(bpy.types.Operator):
    "Poser les clés à partir de la tête de lecture"
    bl_idname = "nemo_kit.underline_trace"
    bl_label = "Animer le soulignement"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"HIDDEN"})
    out: BoolProperty(options={"HIDDEN"})

    def execute(self, context):
        o = here(context, self.i)
        if o is None:
            return {"CANCELLED"}
        souligne_anim.trace(context, o, self.i, self.out)
        return {"FINISHED"}


def draw(c, o, i, shown, lines):
    """La carte de l'effet. shown : les réglages utiles en ce moment ; lines([réglages]) dessine leurs lignes"""
    context, now = bpy.context, o.get(fx_pile.prop(i, "modele"), "simple")
    blank(c, "Allure").operator_menu_enum("nemo_kit.underline_look", "look", text=t.LOOKS.get(now, t.LOOKS["simple"])[0]).i = i
    r = c.row(align=True)
    for out, text, icon in ((False, "Le dessiner", "TRIA_RIGHT"), (True, "L'effacer", "TRIA_LEFT")):
        b = r.operator("nemo_kit.underline_trace", text=text, icon=icon)
        b.i, b.out = i, out

    def before(g):
        if g == "smots" and choisies.editing(context) and o.data.has_selection:
            blank(c, "").operator("nemo_kit.underline", text="Sur les lettres choisies").i = i
    fx_groupes_ui.draw(c, o, i, t.KIND, shown, lines, before=before)


classes = (AK_OT_underline, AK_OT_underline_look, AK_OT_underline_trace)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
