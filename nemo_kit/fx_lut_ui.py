"""Choisir le fichier d'une table de couleurs"""
import bpy
from bpy.props import IntProperty, StringProperty
from . import fx, fx_pile, fx_table


class AK_OT_lut(bpy.types.Operator):
    "Choisir une table de couleurs, un fichier .cube"
    bl_idname = "nemo_kit.lut"
    bl_label = "Choisir une table de couleurs"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.cube", options={"HIDDEN"})
    i: IntProperty(options={"HIDDEN"})
    clear: bpy.props.BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.mode == "OBJECT"

    def invoke(self, context, event):
        if self.clear:
            return self.execute(context)
        self.filepath = context.object.get(fx_pile.prop(self.i, "fichier"), "")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        o = context.object
        q = next((q for n, k, _on in fx_pile.stack(o) if n == self.i and k == "lut" for q in fx_table.FX[k][3] if q[0] == "fichier"), None)
        if q is None:
            return {"CANCELLED"}
        why = fx.set_param(o, self.i, q, "" if self.clear else self.filepath)
        if why:
            self.report({"WARNING"}, why)
            return {"CANCELLED"}
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_lut)


def unregister():
    bpy.utils.unregister_class(AK_OT_lut)
