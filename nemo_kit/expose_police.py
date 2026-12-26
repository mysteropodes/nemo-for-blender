"""La police d'un exemplaire, prise dans un fichier. Celles qui sont déjà dans le projet se choisissent dans le champ, à côté"""
import os
import bpy
from bpy.props import IntProperty, StringProperty
from . import expose_habit as habit, sysfonts
from .comp_lu import comp_of
from .expose_ops import UNDO, picked
from .reperes import T

SORTES = (".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2", ".pfb")


class AK_OT_expose_police(bpy.types.Operator):
    "Choisir la police de cet exemplaire dans un fichier. Les mots, la taille et la couleur ne changent pas"
    bl_idname = "nemo_kit.expose_police"
    bl_label = "Ouvrir une police"
    bl_options = UNDO
    num: IntProperty(options={"HIDDEN"})
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default=";".join("*" + e for e in SORTES), options={"HIDDEN"})

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = next((p + os.sep for p in map(os.path.expanduser, sysfonts.ROOTS) if os.path.isdir(p)), "")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        K = picked(context)
        e = next((e for e in comp_of(K[0]).ak_expose if e.num == self.num), None) if K else None
        if e is None:
            return {"CANCELLED"}
        try:
            f = bpy.data.fonts.load(self.filepath, check_existing=True)
        except RuntimeError as x:
            self.report({"WARNING"}, str(x).strip())
            return {"CANCELLED"}
        for k in K:
            habit.give(k, e, f)
        T().redraw()
        return {"FINISHED"}


classes = (AK_OT_expose_police,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
