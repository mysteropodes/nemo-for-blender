"""Glisser les calques choisis dans le temps au clavier : une image, dix avec Maj, ou jusqu'au bord de la composition. Leurs clés suivent"""
import bpy
from bpy.props import EnumProperty, IntProperty
from . import tlinks
from .reperes import T
from .tl_ops_base import UNDO, _Keyed, free, tops

BORDS = (("START", "Amener au début de la composition"), ("END", "Amener à la fin de la composition"))
TOUCHES = [*[("layers_slide", k, ("alt",) + m, {"by": d * n}) for k, d in (("PAGE_UP", -1), ("PAGE_DOWN", 1)) for m, n in (((), 1), (("shift",), 10))],
           ("layers_slide", "HOME", ("alt",), {"to": "START"}), ("layers_slide", "END", ("alt",), {"to": "END"}),
           ("tl_go", "LEFT_ARROW", ("alt",), {"end": "START"}), ("tl_go", "RIGHT_ARROW", ("alt",), {"end": "END"})]      # ces deux-là avec Cmd, ajouté par touches_after


class AK_OT_layers_slide(_Keyed, bpy.types.Operator):
    "Glisser les calques choisis dans le temps, avec leurs clés"
    bl_idname, bl_label, bl_options = "nemo_kit.layers_slide", "Glisser les calques dans le temps", UNDO
    by: IntProperty(name="Images", options={"SKIP_SAVE"})
    to: EnumProperty(items=[("NO", "Relatif", ""), *((k, n, "") for k, n in BORDS)], options={"SKIP_SAVE"})

    def execute(self, context):
        t, s = T(), context.scene
        L = tops(context, free(context, t.picked_layers(context)))
        if not L:
            self.report({"INFO"}, "Choisir d'abord un calque")
            return {"CANCELLED"}
        for o in L:
            a, b = t.span_of(o, s)
            d = {"NO": self.by, "START": s.frame_start - a, "END": s.frame_end - b}[self.to]
            if d:
                t.move_span(o, d, True)
        tlinks.sync(s)
        t.refresh_visibility(s)
        s.frame_set(s.frame_current)
        t.redraw()
        return {"FINISHED"}


FIND = [(n, "Move layer to beginning, move layer to end, in point, out point, Alt+Début, Alt+Fin", "nemo_kit.layers_slide", {"to": k}, 1) for k, n in BORDS]


def _menu(self, _context):
    self.layout.separator()
    for k, n in BORDS:
        self.layout.operator("nemo_kit.layers_slide", text=n).to = k


def register():
    bpy.utils.register_class(AK_OT_layers_slide)
    bpy.types.AK_MT_layers_time.append(_menu)


def unregister():
    bpy.types.AK_MT_layers_time.remove(_menu)
    bpy.utils.unregister_class(AK_OT_layers_slide)
