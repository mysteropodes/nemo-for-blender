"""Espace, comme dans After : tenue, la main apparaît et tirer déplace la vue ou la timeline ; relâchée sans avoir tiré, elle lance ou arrête la lecture.
L'outil en cours ne change pas : il est là dès que la touche remonte."""
import bpy
from . import apercu_lecture, units
from .units import T, comp_view, in_comp, in_timeline
from .vue_prise import plane, stick


def ours(context):
    """Dans l'espace du kit ou un de ses volets détachés. Ailleurs, Espace reste celle de Blender"""
    return units.at_space(context.workspace) or "ak_volet" in context.screen


def window(area):
    return next(r for r in area.regions if r.type == "WINDOW")


class AK_OT_space_hand(bpy.types.Operator):
    "Espace tenue : tirer déplace la vue. Tapée : lecture ou arrêt"
    bl_idname = "nemo_kit.space_hand"
    bl_label = "Main (Espace)"

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.mode != "EDIT_TEXT" and in_comp(context.scene) and ours(context)

    def invoke(self, context, event):
        self.time = in_timeline(context)
        if not self.time and not comp_view(context):
            return {"PASS_THROUGH"}
        if event.is_repeat:                             # Échap pendant que la touche est encore tenue
            return {"FINISHED"}
        self.used, self.held = False, None
        context.window.cursor_modal_set("HAND")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        k, v = event.type, event.value
        if k in {"SPACE", "WINDOW_DEACTIVATE"} and v != "PRESS" or k == "ESC" or context.area is None:
            return self.end(context, k == "SPACE")
        if k == "LEFTMOUSE":
            self.used, self.held = True, self.grab(context, event) if v in {"PRESS", "DOUBLE_CLICK"} else None
        elif k in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"} and self.held is not None:
            self.pull(context, event)
        elif not k.startswith(("MOUSE", "SPACE", "LEFT", "RIGHT", "MIDDLE")) and v != "PRESS" or "WHEEL" in k or "TRACKPAD" in k:
            return {"PASS_THROUGH"}                     # la lecture en cours, la molette
        return {"RUNNING_MODAL"}

    def end(self, context, up):
        context.window.cursor_modal_restore()
        if up and not self.used:
            apercu_lecture.joue(context)                # les images gardées si l'aperçu est allumé, sinon la lecture de Blender
        return {"FINISHED"}

    def grab(self, context, event):
        """Ce que la main tient : un point de la compo, ou la position de la souris dans la timeline"""
        if self.time:
            return event.mouse_x, event.mouse_y
        r = window(context.area)
        return plane(r, context.space_data.region_3d, event.mouse_x - r.x, event.mouse_y - r.y)

    def pull(self, context, event):
        r = window(context.area)
        if not self.time:
            stick(r, context.space_data.region_3d, self.held, event.mouse_x - r.x, event.mouse_y - r.y)
            context.area.tag_redraw()
            return
        dx, dy = event.mouse_x - self.held[0], event.mouse_y - self.held[1]
        self.held = event.mouse_x, event.mouse_y
        with context.temp_override(region=r):
            if dx:
                bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=int(-dx), deltay=0)
            if dy:
                T().scroll(context, r, context.scene.ak_defile + dy)
        T().redraw()


def register():
    bpy.utils.register_class(AK_OT_space_hand)


def unregister():
    bpy.utils.unregister_class(AK_OT_space_hand)
