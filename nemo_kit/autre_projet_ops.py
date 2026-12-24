"""« Reprendre des calques d'un autre projet » : choisir le fichier, puis la compo et les calques"""
import json
import os
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, StringProperty
from . import autre_projet
from .reperes import in_comp

FIND = [("Reprendre des calques d'un autre projet…", "Import project, Importer un projet, append, ajouter depuis un fichier, .blend, copier une compo d'un projet à l'autre, réutiliser",
         "nemo_kit.other_project", {}, 0)]
_seen = {"path": "", "comps": [], "items": []}          # Blender perd les textes d'une liste qu'on ne garde pas


def _comps(_self, _context):
    return _seen["items"] or [("0", "—", "", 0)]


def _fill(self, _context=None):
    self.layers.clear()
    if not _seen["comps"]:
        return
    for kind, name, deep in _seen["comps"][int(self.comp)][1]:
        x = self.layers.add()
        x.name, x.kind, x.deep, x.on = name, kind, deep, True


def _all(self, _context):
    for x in self.layers:
        x.on = self.every


class AK_TakeLayer(bpy.types.PropertyGroup):
    on: BoolProperty(name="Reprendre", default=True)
    kind: StringProperty()
    deep: IntProperty()


class AK_UL_take(bpy.types.UIList):
    def draw_item(self, _context, layout, _data, x, _icon, _active, _prop, _index):
        r = layout.row(align=True)
        r.prop(x, "on", text="")
        for _ in range(min(x.deep, 6)):
            r.label(text="", icon="BLANK1")
        r.label(text=x.name, icon="FILE_FOLDER" if x.kind == "COLL" else "LAYER_ACTIVE", translate=False)


class AK_OT_other_project(bpy.types.Operator):
    "Choisir un autre projet, puis les calques ou la compo à en copier ici. L'autre projet n'est pas modifié"
    bl_idname = "nemo_kit.other_project"
    bl_label = "Reprendre des calques d'un autre projet"
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.blend", options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and context.mode == "OBJECT"

    def invoke(self, context, _event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        try:
            _seen["comps"] = autre_projet.look(self.filepath)
        except (ValueError, RuntimeError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        _seen["path"] = self.filepath
        _seen["items"] = [(str(i), n, "", i) for i, (n, _l) in enumerate(_seen["comps"])]
        bpy.ops.nemo_kit.other_layers("INVOKE_DEFAULT")
        return {"FINISHED"}


class AK_OT_other_layers(bpy.types.Operator):
    "Copier dans ce projet des calques, ou une compo, du projet choisi"
    bl_idname = "nemo_kit.other_layers"
    bl_label = "Reprendre d'un autre projet"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}
    comp: EnumProperty(name="Compo", items=_comps, update=_fill, options={"SKIP_SAVE"})
    where: EnumProperty(name="Placer dans", default="OPEN", options={"SKIP_SAVE"}, items=[
        ("OPEN", "Compo ouverte", "Les calques cochés, au-dessus des autres ; dans un dossier s'il y en a plusieurs"), ("NEW", "Nouvelle compo", "La compo entière, avec sa taille, sa durée et celles qui y sont posées")])
    every: BoolProperty(name="Tout cocher", default=True, update=_all, options={"SKIP_SAVE"})
    layers: CollectionProperty(type=AK_TakeLayer, options={"SKIP_SAVE"})
    index: IntProperty(options={"SKIP_SAVE"})
    path: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    title: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    names: StringProperty(options={"HIDDEN", "SKIP_SAVE"})      # depuis un script : liste JSON de [sorte, nom]

    def invoke(self, context, _event):
        _fill(self)
        return context.window_manager.invoke_props_dialog(self, width=360, title="Reprendre d'un autre projet", confirm_text="Reprendre")

    def draw(self, _context):
        l = self.layout
        l.label(text=os.path.basename(_seen["path"]), icon="FILE_BLEND", translate=False)
        c = l.column()
        c.use_property_split, c.use_property_decorate = True, False
        c.prop(self, "comp")
        c.row().prop(self, "where", expand=True)
        if self.where == "OPEN":
            l.template_list("AK_UL_take", "", self, "layers", self, "index", rows=min(12, max(4, len(self.layers))), maxrows=12)
            l.prop(self, "every")

    def execute(self, context):
        if self.path:                                   # depuis un script, ou en refaisant la commande
            path, name, pick = self.path, self.title, [tuple(x) for x in json.loads(self.names or "[]")]
        else:
            path, name = _seen["path"], _seen["comps"][int(self.comp)][0]
            on = [(x.kind, x.name) for x in self.layers if x.on]
            pick = [] if len(on) == len(self.layers) else on
            if not on and self.where == "OPEN":
                self.report({"INFO"}, "Cocher au moins un calque")
                return {"CANCELLED"}
        try:
            if self.where == "NEW":
                s = autre_projet.whole(context, path, name)
                self.report({"INFO"}, f"Compo « {s.name} » ajoutée au projet")
                return {"FINISHED"}
            n = autre_projet.layers(context, path, name, pick)
        except (ValueError, RuntimeError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        if not n:
            self.report({"INFO"}, "Cette compo est vide")
            return {"CANCELLED"}
        self.report({"INFO"}, f"{n} calques repris" if n > 1 else "Un calque repris")
        return {"FINISHED"}


def in_menu(l):
    l.operator("nemo_kit.other_project", text="Reprendre des calques d'un autre projet…", icon="APPEND_BLEND")


classes = (AK_TakeLayer, AK_UL_take, AK_OT_other_project, AK_OT_other_layers)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
