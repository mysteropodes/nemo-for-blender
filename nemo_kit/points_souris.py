"""Double-clic sur un calque de forme : les points de son tracé apparaissent et se modifient à la souris, sans prendre la plume.
Tirer un point, une poignée ou un bord. Maj+clic ou un rectangle : plusieurs points. Alt+clic : angle ou courbe. Suppr : enlever. Clic à côté, Échap ou V : revenir au calque."""
import bpy
import numpy as np
from bpy.props import FloatProperty, StringProperty
from mathutils import Vector
from . import masques, pen, pen_points
from .comp import PX
from .gfx import Pen
from .lignes_prises import Push, unit
from .machine import CMD
from .outil_actif import current
from .points_trace import able, boxed, curves, ends, forget, grips, hit, inside, kept, sel, shape, spots, state
from .reperes import comp_view, in_comp
from .style import ACCENT_HI, rgb
from .tirer import Pull

_handle = None


def active(context):
    if context.mode != "OBJECT" or not in_comp(context.scene):
        return False
    t = context.workspace.tools.from_space_view3d_mode("OBJECT")
    return t is not None and t.idname == "ak.trace"


def leave():
    forget()
    return bpy.ops.nemo_kit.tool(tool="SELECT")


def rounded(o, s, i):
    """Alt+clic : un angle devient une courbe, une courbe un angle"""
    paths = pen_points.read(o.data)
    p = paths[s]["pts"][i]
    if any(pen_points.drawn(paths[s], i, h) for h in p[1:3]):
        p[1], p[2], p[3] = p[0].copy(), p[0].copy(), False
    else:
        pen.smooth(paths[s], i)
    pen_points.write(o.data, paths)


class AK_OT_points_edit(bpy.types.Operator):
    "Montrer les points du tracé et les modifier à la souris"
    bl_idname = "nemo_kit.points_edit"
    bl_label = "Modifier les points du tracé"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and context.object is not None

    def execute(self, context):
        from .cage import _watch
        if not able(context.object) or current(context) not in {"SELECT", "ROTATE", "TRACE"}:
            return bpy.ops.nemo_kit.tool(tool="PEN")    # avec un autre outil en main, le double-clic mène à la plume, comme avant
        if not bpy.app.background:
            bpy.ops.wm.tool_set_by_id(name="ak.trace", space_type="VIEW_3D")
        forget()
        sel["o"] = context.object.name
        _watch()                                        # le cadre du calque s'efface
        self.report({"INFO"}, "Points du tracé : tirer un point, une poignée ou un bord. Clic à côté ou Échap pour finir")
        return {"FINISHED"}


# ---------------------------------------------------------------- à la souris
class AK_OT_points_souris(Pull, bpy.types.Operator):
    "Tirer un point, une poignée ou un bord du tracé. Maj+clic ou un rectangle : plusieurs points. Alt+clic : angle ou courbe"
    bl_idname = "nemo_kit.points_souris"
    bl_label = "Modifier les points du tracé"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if not comp_view(context) or context.mode != "OBJECT":
            return {"PASS_THROUGH"}
        o = shape(context)
        if o is None:                                   # un autre calque a été choisi ailleurs : le clic redevient celui de la flèche
            leave()
            return {"PASS_THROUGH"}
        x, y = event.mouse_region_x, event.mouse_region_y
        self.o, self.x, self.y, self.moved, self.push, self.was, self.add = o, x, y, False, None, set(sel["pts"]), event.shift
        self.kind, s, i, c = hit(context, o, x, y) or ("RECT", -1, -1, 0)
        self.at = s, i, c
        if event.alt and self.kind in {"RECT", "SEG"}:  # Alt+glisser tourne la vue
            return {"PASS_THROUGH"}
        if self.kind == "RECT" and event.value == "DOUBLE_CLICK":
            return leave()
        if self.kind == "PT" and event.alt:
            rounded(o, s, i)
            sel["pts"] = {(s, i)}
            pen.keyed(context, o)
            context.area.tag_redraw()
            return {"FINISHED"}
        if self.kind in {"PT", "SEG"} and not self.take({(s, i)} if self.kind == "PT" else ends(o, s, i)):
            context.area.tag_redraw()                   # Maj sur un point choisi : il ne l'est plus, rien à tirer
            return {"FINISHED"}
        if self.kind != "RECT":
            self.push, self.p = Push(context, o), self.local(context, x, y)
            for s, i in sel["pts"]:
                self.push.W[s][i] = 1
        state["hot"] = None
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def take(self, new):
        """Choisit ces points. Rend faux si Maj vient de les enlever"""
        if new <= sel["pts"]:
            if self.add:
                sel["pts"] -= new
            return not self.add
        sel["pts"] = sel["pts"] | new if self.add else new
        self.was = set()                                # tout juste choisis : relâcher sans tirer n'y change rien
        return True

    def local(self, context, x, y):
        v = pen.local(context, self.o, x, y)
        return np.array([v.x * PX, v.y * PX])

    def seen(self, here):
        pass

    def pull(self, context, event, x, y):
        if self.kind == "RECT":
            state["box"] = self.x, self.y, x, y
            sel["pts"] = boxed(context, self.o, state["box"]) | (self.was if self.add else set())
            return
        d = self.local(context, x, y) - self.p
        if event.shift:                                 # Maj : le plus grand des deux axes seulement
            d[np.abs(d) < np.abs(d).max()] = 0
        if self.kind == "GRIP":
            self.push.grip(*self.at, d, event.alt)      # Alt : l'autre côté ne suit plus
        else:
            self.push.move(d)

    def drop(self, context):
        state["box"] = None
        if self.moved:
            if self.push:
                pen.keyed(context, self.o)
        elif self.kind == "RECT" and not self.add:
            if inside(context, self.o, self.x, self.y):
                sel["pts"] = set()
            else:                                       # clic à côté : fini, et le calque qui est là est choisi
                leave()
                bpy.ops.view3d.select("EXEC_DEFAULT", location=(self.x, self.y), deselect_all=True)
        elif self.was and not self.add and self.kind in {"PT", "SEG"}:      # un clic sur un point parmi plusieurs : lui seul
            sel["pts"] = {self.at[:2]} if self.kind == "PT" else ends(self.o, *self.at[:2])

    def undo(self, context):
        state["box"] = None
        if self.push and self.moved:
            self.push.restore()
        elif self.kind == "RECT":
            sel["pts"] = self.was


class AK_OT_points_hover(bpy.types.Operator):
    "Montre ce que prendra le clic"
    bl_idname = "nemo_kit.points_hover"
    bl_label = "Points du tracé : survol"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if context.region_data and context.region.type == "WINDOW":
            o = shape(context)
            now = hit(context, o, event.mouse_region_x, event.mouse_region_y) if o else None
            if now != state["hot"]:
                state["hot"] = now
                context.area.tag_redraw()
        return {"PASS_THROUGH"}


# ---------------------------------------------------------------- au clavier
class AK_OT_points_key(bpy.types.Operator):
    "Points du tracé : supprimer, tout choisir, déplacer au pixel ou finir"
    bl_idname = "nemo_kit.points_key"
    bl_label = "Points du tracé : touche"
    bl_options = {"REGISTER", "UNDO"}
    do: StringProperty()
    x: FloatProperty()
    y: FloatProperty()

    def execute(self, context):
        o = shape(context)
        if o is None or self.do == "END" or self.do == "ESC" and not sel["pts"]:
            return leave()
        paths = pen_points.read(o.data)
        pts = kept(paths)
        if self.do == "ESC":
            sel["pts"] = set()
        elif self.do == "ALL":
            sel["pts"] = {(s, i) for s, q in enumerate(paths) for i in range(len(q["pts"]))}
        elif not pts:
            if self.do == "DEL":                        # surtout pas le calque
                self.report({"INFO"}, "Choisir d'abord des points à supprimer")
                return {"CANCELLED"}
            return {"PASS_THROUGH"}                     # les flèches déplacent le calque
        elif self.do == "DEL":
            self.delete(context, o, paths, pts)
        else:
            d = masques.where(o).to_3x3().inverted_safe() @ Vector((self.x, -self.y, 0))
            h = Push(context, o)
            for s, i in pts:
                h.W[s][i] = 1
            h.move(np.array(d[:2]))
            h.done(context)
        if context.area:
            context.area.tag_redraw()
        return {"FINISHED"}

    def delete(self, context, o, paths, pts):
        for s, i in sorted(pts, reverse=True):
            pen.remove_point(paths, s, i)
        paths = [q for q in paths if len(q["pts"]) > 1]     # un point seul ne se voit plus
        sel["pts"] = set()
        if paths:
            pen_points.write(o.data, paths)
            pen.keyed(context, o)
        else:
            pen.discard(context, o)
            leave()


# ---------------------------------------------------------------- dessin sur la compo
def _gone():
    """Un autre calque a été choisi, ou celui-ci n'est plus là : la flèche ordinaire revient"""
    c = bpy.context
    for w in c.window_manager.windows:
        a = next((a for a in w.screen.areas if a.type == "VIEW_3D"), None)
        if a is None:
            continue
        with c.temp_override(window=w, area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
            if active(bpy.context) and shape(bpy.context) is None:
                leave()


def _draw():
    c = bpy.context
    try:
        if c.region_data is None or not active(c):
            return
        o = shape(c)
        if o is None and not bpy.app.timers.is_registered(_gone):
            bpy.app.timers.register(_gone, first_interval=0)
        if o is None or c.screen.is_animation_playing:
            return
        p, u, hot = Pen(), unit, state["hot"]
        line, white, dark = rgb(ACCENT_HI), rgb("FFFFFF"), rgb("10141C")
        paths = pen_points.shown(o)
        spot = spots(c, o, paths)
        for s, S in enumerate(curves(c, o, paths)):
            for i, L in enumerate(S):
                p.line([tuple(v) for v in L], line, u(2.6 if hot and hot[:3] == ("SEG", s, i) else 1.4))
        for s, i, side, h in grips(paths, spot):
            p.line([tuple(spot[s][i, 0]), tuple(h)], white[:3] + (.8,), u(1))
            p.dot(*h, u(4.6 if hot == ("GRIP", s, i, side) else 3.6), white, dark, u(1))
        for s, S in enumerate(spot):
            for i, (x, y) in enumerate(S[:, 0]):
                on, r = (s, i) in sel["pts"], u(4.6 if hot and hot[:3] == ("PT", s, i) else 3.6)
                p.box(x, y, r, r, line if on else white, 0, dark if on else line, u(1.2))
        if state["box"]:
            x0, y0, x1, y1 = state["box"]
            p.rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), line[:3] + (.14,))
            p.line([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], line, u(1), closed=True)
        p.flush()
    except ReferenceError:
        pass


ev = lambda t, v="PRESS", **m: {"type": t, "value": v, **m}
_k = lambda t, do, x=0.0, y=0.0, **m: ("nemo_kit.points_key", ev(t, **m), {"properties": [("do", do), ("x", x), ("y", y)]})
AK_T_trace = type("AK_T_trace", (bpy.types.WorkSpaceTool,), {
    "bl_space_type": "VIEW_3D", "bl_context_mode": "OBJECT", "bl_idname": "ak.trace", "bl_label": "Points du tracé", "bl_description": "Modifier à la souris les points de la forme double-cliquée", "bl_icon": "ops.generic.select", "bl_cursor": "DEFAULT", "bl_widget": None,
    "bl_keymap": (*(("nemo_kit.points_souris", ev("LEFTMOUSE", v, any=True), None) for v in ("PRESS", "DOUBLE_CLICK")), ("nemo_kit.points_hover", ev("MOUSEMOVE", "ANY", any=True), None),
                  _k("BACK_SPACE", "DEL"), _k("DEL", "DEL"), _k("ESC", "ESC"), _k("RET", "END"), _k("NUMPAD_ENTER", "END"), _k("A", "ALL", **{CMD: True}),
                  *(_k(k + "_ARROW", "MOVE", x * n, y * n, **m) for k, x, y in (("LEFT", -1, 0), ("RIGHT", 1, 0), ("UP", 0, -1), ("DOWN", 0, 1)) for m, n in (({}, 1), ({"shift": True}, 10))))})
classes = (AK_OT_points_edit, AK_OT_points_souris, AK_OT_points_hover, AK_OT_points_key)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
