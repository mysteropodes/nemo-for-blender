"""Double-clic sur un bouton d'outil, comme dans After : une forme aux mesures de la compo ou de l'image choisie, la vue ajustée, ou à 100 %"""
import bpy
from bpy.props import StringProperty
from . import pen_choix
from .outils_familles import SHAPES
from .tools import cut, new_shape, write_shape
from .units import T
from .cadres import box



def shape(op, context, kind):
    """La forme remplit la compo ; sur Masque, le calque choisi en reçoit un à ses mesures"""
    k = pen_choix.decoupe(context)
    o = new_shape(context, kind)
    if k:
        c = box(k)
        lo, hi = (min(v[i] for v in c) for i in (0, 1)), (max(v[i] for v in c) for i in (0, 1))
        (x0, y0), (x1, y1) = lo, hi
        write_shape(o.data, kind, x1 - x0, y1 - y0)
        m = k.matrix_world.copy()
        o.rotation_euler, o.scale = m.to_euler(), m.to_scale()
        o.location.xy = (m @ type(m.translation)(((x0 + x1) / 2, (y0 + y1) / 2, 0))).xy
        cut(op, context, k, o)
    else:
        r = context.scene.render
        write_shape(o.data, kind, r.resolution_x / 100, r.resolution_y / 100)
        o.location.xy = 0, 0
        pen_choix.neuve()


class AK_OT_tool_twice(bpy.types.Operator):
    "Double-clic sur un outil : la forme aux mesures de la compo ou de l'image choisie, la vue ajustée, ou à 100 %"
    bl_idname, bl_label = "nemo_kit.tool_twice", "Double-clic sur un outil"
    bl_options = {"UNDO", "INTERNAL"}
    tool: StringProperty()

    def execute(self, context):
        if self.tool in SHAPES:
            shape(self, context, self.tool)
        else:
            bpy.ops.nemo_kit.viewer(do="zoom", value="FIT" if self.tool == "HAND" else "100")
        if T():
            T().redraw()
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_tool_twice)


def unregister():
    bpy.utils.unregister_class(AK_OT_tool_twice)
