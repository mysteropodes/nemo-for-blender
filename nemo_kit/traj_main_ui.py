"""Dessiner la trajectoire à la souris : on lance, on appuie dans la compo et on bouge. La compo joue pendant le geste, et le calque garde le rythme de la main."""
import json
import math
import time
import bpy
from bpy.props import BoolProperty, FloatProperty, StringProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from . import traj, traj_main
from .gfx import Pen
from .reperes import T, dans_la_compo, in_comp
from .style import rgb
from .temps_lecture import case, clock
from .vue_prise import on_plane

live = {"on": False, "way": [], "ready": ""}            # ce qui se voit pendant le geste
_handle = None
FREE = {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM"}


def frame_of(o):
    """De l'espace de la compo à celui de la Position"""
    return (o.parent.matrix_world @ o.matrix_parent_inverse).inverted_safe() if o.parent else None


def layers(context):
    return [o for o in T().picked_layers(context) if o.type != "CAMERA"] if T() else []


class AK_OT_traj_hand(bpy.types.Operator):
    """Enregistre un geste : appuyer dans la compo, bouger, relâcher. Le calque suit la main à son rythme, en partant de l'image affichée"""
    bl_idname = "nemo_kit.traj_hand"
    bl_label = "Dessiner la trajectoire à la souris"
    bl_options = {"REGISTER", "UNDO"}
    simple: FloatProperty(name="Simplifier", description="Écart permis avec le geste. Plus il est grand, moins il y a de clés. À 0, une clé par image", default=4, min=0, soft_max=30, subtype="PIXEL")
    calm: FloatProperty(name="Lisser la main", description="Efface le tremblement", default=1.5, min=0, soft_max=8)
    pace: FloatProperty(name="Vitesse du geste (%)", description="À 50 %, la compo joue deux fois moins vite pendant le geste : le résultat va deux fois plus vite que la main", default=100, min=5, max=400, precision=0)
    orient: BoolProperty(name="Orienter le long du tracé", default=False)
    said: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT" and not live["on"]

    def invoke(self, context, event):
        if context.area is None or context.area.type != "VIEW_3D" or context.region_data is None or context.region.type != "WINDOW":
            return dans_la_compo(context, "traj_hand")
        L = layers(context)
        why = next((w for o in L if (w := traj_main.ready(o))), "") if L else "Sélectionner d'abord le calque à déplacer"
        if why:
            self.report({"INFO"}, why)
            return {"CANCELLED"}
        if context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        self.said, self.S, self.t0, self.f0 = "", [], None, context.scene.frame_current
        self.names = [o.name for o in L]
        self.shut, self.was, self.timer = [], {o.name: tuple(o.location) for o in L}, None
        live.update(on=True, way=[], ready=L[0].name, area=context.area.as_pointer())
        context.window.cursor_modal_set("CROSSHAIR")
        context.workspace.status_text_set("Appuyer dans la compo et bouger : la trajectoire s'enregistre au rythme de la main    Relâcher : finir    Échap : annuler")
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    # ---------------------------------------------------------------- pendant le geste
    def begin(self, context, event):
        self.at = on_plane(context, event.mouse_region_x, event.mouse_region_y)
        self.t0, self.S = time.perf_counter(), [(0.0, 0.0, 0.0)]
        L = [context.scene.objects[n] for n in self.names if n in context.scene.objects]
        for o in L:                                     # la main seule place le calque
            seen = o.evaluated_get(context.evaluated_depsgraph_get())
            here = seen.location + seen.delta_location
            self.shut += traj_main.muted(o)
            o.location = [here[i] - o.delta_location[i] if i < 2 else seen.location[i] for i in range(3)]
        for q in self.shut:
            q.mute = True
        self.from_, self.back = {o.name: tuple(o.location) for o in L}, {o.name: frame_of(o) for o in L}
        self.timer = context.window_manager.event_timer_add(1 / 60, window=context.window)

    def follow(self, context, event):
        t = time.perf_counter() - self.t0
        d = on_plane(context, event.mouse_region_x, event.mouse_region_y) - self.at
        if event.type != "TIMER":
            self.S.append((t, d.x, d.y))
            live["way"].append((event.mouse_region_x, event.mouse_region_y))
        sc = context.scene
        f = self.f0 + int(t * self.rate(sc))
        last = T().work_span(sc)[1] if sc.use_preview_range else sc.frame_end
        if f != sc.frame_current and f <= last:
            sc.frame_set(f)
        self.carry(context, d)
        context.area.tag_redraw()
        return f <= last

    def carry(self, context, d):
        for n, p in self.from_.items():
            o = context.scene.objects.get(n)
            if o:
                v = self.back[n].to_3x3() @ d if self.back[n] else d
                o.location = p[0] + v.x, p[1] + v.y, p[2]

    def rate(self, sc):
        return sc.render.fps / sc.render.fps_base * self.pace / 100

    def restore(self, context):
        live.update(on=False, way=[])
        for q in self.shut:
            q.mute = False
        self.shut = []
        if self.timer:
            context.window_manager.event_timer_remove(self.timer)
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        for n, p in self.was.items():
            if n in context.scene.objects:
                context.scene.objects[n].location = p
        context.scene.frame_set(self.f0)
        context.area.tag_redraw()

    def modal(self, context, event):
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self.restore(context)
            return {"CANCELLED"}
        if self.t0 is None:
            r = context.region
            if event.type == "LEFTMOUSE" and event.value == "PRESS":
                if not (0 <= event.mouse_region_x < r.width and 0 <= event.mouse_region_y < r.height):
                    self.restore(context)
                    return {"CANCELLED"}
                self.begin(context, event)
            return {"PASS_THROUGH"} if event.type in FREE else {"RUNNING_MODAL"}
        up = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if up or event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE", "TIMER"}:
            if self.follow(context, event) and not up:
                return {"RUNNING_MODAL"}
            self.S.append((time.perf_counter() - self.t0, *self.S[-1][1:]))
            start = {n: self.from_[n] for n in self.from_}
            self.restore(context)
            if len(self.S) < 4 or max(math.hypot(x, y) for _t, x, y in self.S) < .02:
                self.report({"INFO"}, "Geste trop court : appuyer, bouger, puis relâcher")
                return {"CANCELLED"}
            self.said = json.dumps({"f": self.f0, "o": start, "s": [[round(v, 4) for v in q] for q in self.S]})
            return self.execute(context)
        return {"RUNNING_MODAL"}

    # ---------------------------------------------------------------- les clés
    def execute(self, context):
        if not self.said:
            return {"CANCELLED"}
        R, sc = json.loads(self.said), context.scene
        P = traj_main.per_frame(R["s"], self.rate(sc))
        if len(P) < 2:
            self.report({"INFO"}, "Geste trop court : appuyer, bouger, puis relâcher")
            return {"CANCELLED"}
        when, n = clock(sc, R["f"]), 0
        for name, p in R["o"].items():
            o = sc.objects.get(name)
            if o is None or traj_main.ready(o):
                continue
            m = frame_of(o)
            Q = P @ [[m[0][0], m[1][0]], [m[0][1], m[1][1]]] if m else P
            n = traj_main.write(o, case(when(o)), Q + p[:2], self.simple / 100, self.calm)
            if self.orient and hasattr(o, "ak_orient"):
                o.ak_orient = True
        sc.frame_set(R["f"])
        T().redraw()
        self.report({"INFO"}, f"{n} clés, sur {len(P)} images")
        return {"FINISHED"}


def _draw():
    c = bpy.context
    if not live["on"] or c.area is None or c.area.as_pointer() != live.get("area"):
        return
    o = c.scene.objects.get(live["ready"])
    p, u = Pen(), T().px
    if len(live["way"]) > 1:
        p.line(live["way"], rgb("10141C")[:3] + (.5,), u(3.4))
        p.line(live["way"], rgb("FFFFFF")[:3] + (.95,), u(1.6))
    elif o:
        q = location_3d_to_region_2d(c.region, c.region_data, o.matrix_world.translation)
        if q:
            p.dot(q.x, q.y, u(5), rgb("FFFFFF")[:3] + (.25,), rgb("FFFFFF"), u(1.2))
    p.flush()


def register():
    global _handle
    bpy.utils.register_class(AK_OT_traj_hand)
    _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    bpy.utils.unregister_class(AK_OT_traj_hand)
