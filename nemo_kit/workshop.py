"""L'onglet « Outils » de la colonne de droite : les modules qui le composent, leurs commandes dans la recherche, leurs lignes dans le menu Fenêtre."""
import bpy
from bpy.props import BoolProperty, StringProperty
from . import bench, comps, connect, copies, docking, explode, floating, names, palette, panes, physics, poses, spring, units, web
from .units import in_comp

MODULES = (bench, palette, explode, copies, connect, poses, spring, names, comps, physics, web)
FIND = [q for m in MODULES for q in getattr(m, "FIND", ())]             # (nom, autres mots, opérateur, réglages, à lancer dans la timeline)
TOOLS = {m.__name__.rpartition(".")[2]: m.Pane for m in MODULES[1:]}
TABS = (("Texte", "Animation de texte"), ("Shapper", "Shapper"), ("Suivi", "Suivi"), ("Rendu", "File de rendu"), ("Boutons", "Mes boutons"), ("Scripts", "Scripts"))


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
    name: StringProperty()                              # un outil (TOOLS) ou un onglet (TABS)

    def execute(self, context):
        if not in_comp(context.scene) or not units.at_space(floating.main().workspace):
            self.report({"INFO"}, "Ouvrir d'abord l'onglet Motion")
            return {"CANCELLED"}
        if self.name in TOOLS:                          # le choisi déplié, les autres repliés : il est tout de suite sous les yeux
            for k in TOOLS:
                setattr(context.window_manager, "ak_open_" + k, k == self.name)
        tab = "Outils" if self.name in TOOLS else self.name
        side = docking.home(tab)[1] or "R"              # la colonne, ou la fenêtre, où l'utilisateur a rangé cet onglet
        if side.startswith("F:") or floating.state(side):
            panes.show(context, tab, "R")
        else:                                           # colonne fermée : on la remet, puis on choisit l'onglet
            floating.attach(side)
            bpy.app.timers.register(lambda: panes.show(bpy.context, tab, "R"), first_interval=.8)
        return {"FINISHED"}


def menu(l):
    """Lignes du menu Fenêtre"""
    for k, n in TABS:
        l.operator("nemo_kit.tool_show", text=n, icon="BLANK1").name = k
    l.separator()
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
