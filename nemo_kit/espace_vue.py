"""La vue et le curseur du dessin dans l'espace : la vue se tourne d'elle-même vers un plan qu'elle voit par la tranche, et un cercle posé sur le plan montre où et comment le trait va tomber."""
import math
import time
import bpy
from bpy.props import FloatVectorProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Matrix, Quaternion, Vector
from . import espace
from .espace_plan import busy, toward
from .gfx import Pen, text, width
from .reperes import T, gesture
from .strokes2d import live, tool
from .style import rgb

FLAT = .45                                              # sous ce cosinus, le plan est trop couché pour y dessiner à l'aise
LAST = .35                                              # durée du mouvement, en secondes
_handle = None
bars = []                                               # flybar y met ce qui dit si la barre flottante est sous la souris


def aim(context):
    """L'orientation d'où le plan se voit de trois quarts, l'horizon droit, ou None s'il se voit déjà bien"""
    m = espace.plane(context)
    n, eye = m.col[2].xyz, toward(context.region_data, m.translation)
    k = n @ eye
    if context.scene.ak_espace.kind not in espace.TURN or abs(k) > FLAT:
        return None
    n = n if k > -1e-3 else -n
    side = eye - n * (eye @ n)
    v = (n * .8 + side.normalized() * .6).normalized()
    # monter ou descendre d'abord : l'œil garde un peu de côté, sinon un sol vu de face n'a plus de profondeur
    turn, tip = math.atan2(v.x, v.z) if math.hypot(v.x, v.z) > 1e-3 else 0.0, -math.asin(max(-1, min(1, v.y)))
    if abs(n.y) < .5:
        tip -= math.radians(14)
    return Quaternion((0, 1, 0), turn) @ Quaternion((1, 0, 0), tip)


def show(context):
    """Tourne la vue vers le plan s'il se voit par la tranche → vrai si elle bouge"""
    if context.region_data is None or not espace.active(context):
        return False
    q = aim(context)
    if q is None:
        return False
    espace.walk(context, True, False)
    bpy.ops.nemo_kit.vue_glisse("INVOKE_DEFAULT", to=q)
    return True


class AK_OT_vue_glisse(bpy.types.Operator):
    "Amène la vue en douceur vers cette orientation"
    bl_idname = "nemo_kit.vue_glisse"
    bl_label = "Tourner la vue vers le plan"
    bl_options = {"INTERNAL"}
    to: FloatVectorProperty(size=4, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        self.r3, self.q0, self.t0 = context.region_data, context.region_data.view_rotation.copy(), time.perf_counter()
        self.timer = context.window_manager.event_timer_add(1 / 60, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        press = event.value == "PRESS" and event.type not in {"TIMER", "MOUSEMOVE"}
        if event.type != "TIMER" and not press:
            return {"PASS_THROUGH"}
        k = 1.0 if press else min(1.0, (time.perf_counter() - self.t0) / LAST)       # un clic n'attend pas : la vue arrive d'un coup
        self.r3.view_rotation = self.q0.slerp(Quaternion(self.to), k * k * (3 - 2 * k))
        context.area.tag_redraw()
        if k < 1:
            return {"PASS_THROUGH"}
        context.window_manager.event_timer_remove(self.timer)
        return {"FINISHED", "PASS_THROUGH"}


# ---------------------------------------------------------------- le curseur couché sur le plan
def under(context, x, y):
    """Où tomberait le trait sous la souris → (repère de la surface, tient-il ?)"""
    e, (a, d) = context.scene.ak_espace, espace.ray(context, x, y)
    if e.kind == "SHAPES":
        hit = espace.on_forms(context, a, d)
        if hit is None:
            return None, False
        return Matrix.Translation(hit[0]) @ hit[1].to_track_quat("Z", "Y").to_matrix().to_4x4(), True
    m = espace.plane(context, espace.near_stroke(context, x, y) if e.snap else None)
    p = espace.meet(m, a, d)
    if p is None or espace.edge_on(context, m):
        return None, False
    return Matrix.Translation(p) @ m.to_3x3().to_4x4(), True


def _warn(x, y):
    """À côté de la souris : ici un clic ne dessine pas encore, il tourne la vue"""
    s, p, u = "Plan vu par la tranche : un clic tourne la vue", Pen(), T().ui_scale()
    p.rect(x + 16 * u, y - 34 * u, x + 32 * u + width(s, 11 * u), y - 12 * u, rgb("10141C", .88), 5 * u)
    p.flush()
    text(x + 24 * u, y - 27 * u, s, 11 * u, rgb("FFFFFF"))


def _cursor(xy):
    c = bpy.context
    try:
        if c.region_data is None or not espace.active(c) or c.mode != "PAINT_GREASE_PENCIL" or live["on"] or busy() or gesture() or c.screen.is_animation_playing or tool(c) not in {"BRUSH", "G_LINE", "G_BOX", "G_CIRCLE"}:
            return
        r, r3 = c.region, c.region_data
        x, y = xy[0] - r.x, xy[1] - r.y
        if any(f(c, x, y) for f in bars):
            return
        m, good = under(c, x, y)
        if not good:
            if c.scene.ak_espace.kind != "SHAPES" and aim(c) is not None:
                _warn(*xy)
            return
        p, u = m.translation, T().ui_scale()
        size = espace.size_at(c, p) * 16 * u
        up = m.col[2].xyz if m.col[2].xyz @ toward(r3, p) > 0 else -m.col[2].xyz
        L = [location_3d_to_region_2d(r, r3, m @ Vector((math.cos(t) * size, math.sin(t) * size, 0))) for t in (i * math.tau / 32 for i in range(33))]
        S = [location_3d_to_region_2d(r, r3, p), location_3d_to_region_2d(r, r3, p + up * size * 1.4)]
    except (AttributeError, ReferenceError):
        return
    if None in L or None in S:
        return
    pen = Pen()
    for col, w in ((rgb("10141C", .7), 3.4), (rgb("FFFFFF", .95), 1.5)):
        pen.line([Vector((q.x + r.x, q.y + r.y)) for q in L], col, w * u)
        pen.line([Vector((q.x + r.x, q.y + r.y)) for q in S], col, w * u)       # la petite tige dit de quel côté le plan regarde
    pen.flush()


def register():
    global _handle
    bpy.utils.register_class(AK_OT_vue_glisse)
    if not bpy.app.background:
        _handle = bpy.types.WindowManager.draw_cursor_add(_cursor, (), "VIEW_3D", "WINDOW")


def unregister():
    global _handle
    if _handle:
        bpy.types.WindowManager.draw_cursor_remove(_handle)
        _handle = None
    bpy.utils.unregister_class(AK_OT_vue_glisse)
