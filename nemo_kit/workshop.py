"""L'onglet « Outils » de la colonne de droite : les modules qui le composent, leurs commandes dans la recherche, leurs lignes dans le menu Fenêtre."""
import bpy
from bpy.props import BoolProperty, StringProperty
from . import bench, comps, connect, copies, docking, explode, floating, names, palette, palette_ops, palette_releve, palette_volet, physics, poses, spring, units, web
from .units import in_comp

MODULES = (bench, palette, palette_ops, palette_releve, palette_volet, explode, copies, connect, poses, spring, names, comps, physics, web)
FIND = [q for m in MODULES for q in getattr(m, "FIND", ())]             # (nom, autres mots, opérateur, réglages, à lancer dans la timeline)
TOOLS = {m.__name__.rpartition(".")[2]: m.Pane for m in MODULES[1:] if m not in {palette_ops, palette_releve, palette_volet}} | {"palette": palette_volet.Pane}


class AK_PT_tools(bpy.types.Panel):
    bl_label = "Outils"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Outils"
    bl_options = {"HIDE_HEADER"}

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene)

    def draw(self, context):
        for k, p in TOOLS.items():
            head, body = self.layout.panel_prop(context.window_manager, "ak_open_" + k)
            head.label(text=p.bl_label)
            if body:
                q = p()
                q.layout = body
                q.draw(context)


class AK_OT_tool_show(bpy.types.Operator):
    "Ouvrir dans la colonne de droite"
    bl_idname = "nemo_kit.tool_show"
    bl_label = "Ouvrir un volet"
    bl_options = {"INTERNAL"}
    name: StringProperty()                              # un outil (TOOLS) ou un onglet

    def execute(self, context):
        if not in_comp(context.scene) or not units.at_space(floating.main().workspace):
            self.report({"INFO"}, "Ouvrir d'abord l'onglet Motion")
            return {"CANCELLED"}
        if self.name in TOOLS:                          # le choisi déplié, les autres repliés : il est tout de suite sous les yeux
            for k in TOOLS:
                setattr(context.window_manager, "ak_open_" + k, k == self.name)
        docking.demande("Outils" if self.name in TOOLS else self.name)
        return {"FINISHED"}


def menu(l):
    """Lignes du menu Fenêtre : les outils rangés dans le volet Outils"""
    for k, p in TOOLS.items():
        l.operator("nemo_kit.tool_show", text=p.bl_label, icon="BLANK1").name = k


classes = (AK_OT_tool_show, AK_PT_tools)


def register():
    for m in MODULES:
        m.register()
    for k in TOOLS:
        setattr(bpy.types.WindowManager, "ak_open_" + k, BoolProperty(name=TOOLS[k].bl_label, default=k == "palette", options={"SKIP_SAVE"}))
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for k in TOOLS:
        delattr(bpy.types.WindowManager, "ak_open_" + k)
    for m in reversed(MODULES):
        m.unregister()
