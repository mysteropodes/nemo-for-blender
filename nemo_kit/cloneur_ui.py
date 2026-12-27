"""Le panneau du Duplicateur animé : les modèles, les groupes repliables, et ce qu'il attend tant qu'il n'a pas de tracé."""
import bpy
from bpy.props import IntProperty, StringProperty
from . import cloneur_pose, cloneur_table as table, fx, fx_groupes_ui, layers
from .fx_cartes import blank
from .fx_pile import prop, stack


def here(context, i):
    o = context.object
    return o if o and any(n == i and k == table.KIND for n, k, _on in stack(o)) else None


class AK_OT_cloneur_model(bpy.types.Operator):
    "Remplacer les réglages par ceux de ce modèle"
    bl_idname = "nemo_kit.cloneur_model"
    bl_label = "Modèle de duplicateur"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty()
    name: StringProperty()

    def execute(self, context):
        o = here(context, self.i)
        if o is None or self.name not in table.MODELS:
            return {"CANCELLED"}
        cloneur_pose.model(o, self.i, self.name, context.scene)
        if table.MODELS[self.name].get("espace") and not o.get("ak_3d"):       # à plat, sa profondeur serait écrasée
            layers.set_3d(context.scene, [o], True, True)
        fx.rebuild(o)
        return {"FINISHED"}

    def invoke(self, context, event):
        if self.name:
            return self.execute(context)
        i = self.i

        def draw(menu, _context):
            for n in table.MODELS:
                b = menu.layout.operator("nemo_kit.cloneur_model", text=n)
                b.i, b.name = i, n
        context.window_manager.popup_menu(draw, title="Modèle de duplicateur")
        return {"FINISHED"}


def draw(c, o, i, shown, lines):
    """shown : les réglages utiles en ce moment ; lines([réglages]) dessine leurs lignes"""
    b = blank(c, "Modèle").operator("nemo_kit.cloneur_model", text="Choisir…", icon="PRESET")
    b.i, b.name = i, ""
    if int(o.get(prop(i, "dispo"), 0)) in (table.PATH, table.FILL) and not o.get(prop(i, "trace")):
        h = c.row()
        h.active = False
        h.label(text="Choisir la forme ou le tracé qui range les copies", icon="INFO")
    if not o.get("ak_3d") and table.deep(lambda k: o.get(prop(i, k), 0)):
        h = c.box().column(align=True)
        h.label(text="Pour voir la profondeur, passer ce calque en 3D", icon="INFO")
        h.operator("nemo_kit.layer_3d", text="Passer en 3D", icon="CUBE")
    fx_groupes_ui.draw(c, o, i, table.KIND, shown, lines)


classes = (AK_OT_cloneur_model,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
