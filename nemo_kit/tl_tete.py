"""La tête de lecture qu'on tire : c'est le geste de Blender (son, images par seconde), et avec Maj elle saute de clé en bord de calque, en marqueur et en bout de zone de travail"""
import bpy
from . import tempo, tete_butee
from .tl_ops_cles import stops
from .units import T, in_timeline

REACH = 12                                              # l'aimant attrape à cette distance


def nearest(context, x, full=True):
    """L'image à prendre pour ce point de la règle, aimant compris. Sans « full », seul le tempo attire"""
    t, region, s = T(), context.region, context.scene
    f = region.view2d.region_to_view(x, 0)[0]
    best = min((stops(context, t.layers(context)) | set(t.work_span(s)) if full else set()) | ({tempo.near(s, f)} if tempo.holds(s) else set()), key=lambda g: abs(g - f), default=f)
    return round(best if abs(best - f) <= t.px(REACH) * t.frames_per_pixel(region) else f)


class AK_OT_head(bpy.types.Operator):
    "Tirer la tête de lecture. Maj : elle s'accroche aux clés, aux bords des calques, aux marqueurs et à la zone de travail"
    bl_idname, bl_label = "nemo_kit.head", "Tête de lecture"

    def invoke(self, context, event):
        if not in_timeline(context) or context.region.type != "WINDOW":
            return {"PASS_THROUGH"}
        if "RUNNING_MODAL" in bpy.ops.nemo_kit.head_apercu("INVOKE_DEFAULT"):       # l'aperçu a des images gardées : il les montre
            return {"FINISHED"}
        if context.scene.ak_2d:
            return {"PASS_THROUGH"}
        bpy.ops.anim.change_frame("INVOKE_DEFAULT")
        context.window_manager.modal_handler_add(self)      # inscrit après le geste de Blender : lit chaque événement avant lui
        self.snap(context, event)
        return {"RUNNING_MODAL"}

    def snap(self, context, event):
        """L'aimant et la butée du début → vrai si l'un des deux a choisi l'image, à la place du geste de Blender"""
        s, aimant = context.scene, event.shift or tempo.holds(context.scene)
        vise = nearest(context, event.mouse_region_x, event.shift) if aimant else round(context.region.view2d.region_to_view(event.mouse_region_x, 0)[0])
        f = tete_butee.tient(s, vise)
        if not aimant and f == vise:
            return False
        if f != s.frame_current:
            s.frame_set(f)
        return True

    def modal(self, context, event):
        if event.type in {"LEFTMOUSE", "ESC", "RIGHTMOUSE"}:
            return {"FINISHED", "PASS_THROUGH"}         # le geste de Blender se termine sur le même événement
        if event.type in {"MOUSEMOVE", "LEFT_SHIFT", "RIGHT_SHIFT"} and self.snap(context, event):
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"}


def register():
    bpy.utils.register_class(AK_OT_head)


def unregister():
    bpy.utils.unregister_class(AK_OT_head)
