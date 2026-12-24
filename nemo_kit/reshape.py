"""Modifier les lignes, une par une, dans un dessin comme dans un tracé à la plume.
Tirer la ligne n'importe où : le reste suit de moins en moins loin (Rive). Tirer un point : lui et son voisinage. Aimant : tout ce que le cercle attrape (Shapper).
Un trait dessiné à la main a des centaines de points : on n'en montre que quelques-uns, ceux qui font sa forme."""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, StringProperty
from mathutils import Vector
from . import pen, pen_points, reperes
from .comp import PX
from .gfx import Pen, arc
from .lignes_prises import Push, able, choose, chosen, circle, far, forget, look, points, sel, state, under, unit, way
from .machine import CMD
from .reperes import in_comp
from .style import ACCENT_HI, rgb
from .tirer import Pull
from .traits_points import bell, places, project

MODES = (("POINTS", "Ligne et points", "Tirer la ligne : elle plie en douceur. Tirer un de ses points : lui seul et ce qui l'entoure. Cmd : déplacer la ligne entière"),
         ("MAGNET", "Aimant", "Pousser tout ce qui est dans le cercle, fort au centre et de moins en moins vers le bord"))
_handle = None


# ---------------------------------------------------------------- à la souris
class AK_OT_reshape(Pull, bpy.types.Operator):
    "Modifier les lignes. Tirer la ligne : elle plie en douceur. Tirer un point : lui et son voisinage. Maj : plusieurs points. Cmd : la ligne entière. Alt+clic sur un point de plume : angle ou courbe"
    bl_idname = "nemo_kit.reshape"
    bl_label = "Modifier les lignes"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        from .reperes import comp_view
        from . import outil_actif, tools, vue_prise
        if not comp_view(context) or context.mode != "OBJECT":
            return {"PASS_THROUGH"}
        wm = context.window_manager
        x, y = event.mouse_region_x, event.mouse_region_y
        self.x, self.y, self.moved, self.push, self.kind = x, y, False, None, ""
        now, hit = chosen(context), None
        if wm.ak_line_mode == "MAGNET":
            o = now[0] if now else context.object if able(context.object) and context.object.select_get() and not context.object.hide_select else None
            if o is None:
                hit = under(context, x, y)
                if hit is None:
                    self.report({"INFO"}, "Choisir d'abord un dessin ou une forme")
                    return {"CANCELLED"}
                o = hit[0]
                outil_actif.focus(context, o)
            self.o, self.p = o, self.local(context, o, x, y)
            self.push = circle(context, o, self.p, wm.ak_line_radius, now and now[1], wm.ak_line_smooth)
            if self.push is None:
                self.report({"INFO"}, "Aucun point dans le cercle : l'agrandir avec la touche ]")
                return {"CANCELLED"}
            return self.go(context)
        if now:
            r = self.on_point(context, event, *now)
            if r:
                return r
        hit = under(context, x, y)
        if hit:
            o, q, k, t = hit
            choose(context, o, q)
            self.o, self.p = o, self.local(context, o, x, y)
            self.push = Push(context, o)
            if event.oskey or event.ctrl:
                n, a, b = self.push.slot(q)
                self.push.W[n][a:b] = 1
            else:
                self.push.pull(q, k, t, wm.ak_line_reach / 100)
            self.kind = "LINE"
            if not event.shift:
                sel["pts"] = set()
            return self.go(context)
        if now:
            self.kind, self.o, self.keep = "RECT", now[0], set(sel["pts"]) if event.shift else set()
            return self.go(context)
        u = tools.under(context, vue_prise.on_plane(context, x, y), {"CURVE", "GREASEPENCIL"})
        outil_actif.focus(context, u) if u else None
        return {"FINISHED"}

    def go(self, context):
        state["hot"] = None                             # elle montrait la ligne d'avant le geste
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def local(self, context, o, x, y):
        v = pen.local(context, o, x, y)
        return np.array([v.x * PX, v.y * PX])

    def on_point(self, context, event, o, q):
        """La souris est-elle sur un point, ou une poignée, de la ligne choisie ?"""
        m, K = np.array([self.x, self.y], float), points(o, q)
        self.o, self.p = o, self.local(context, o, self.x, self.y)
        if o.type == "CURVE" and len(sel["pts"]) == 1:
            i = next(iter(sel["pts"]))
            p = pen_points.read(o.data)[q["id"]]["pts"][i]
            for c in (2, 1):
                if (p[c] - p[0]).length > 1e-5 and np.linalg.norm(project(context, o, look(o, np.array([p[c][:2]]) * PX))[0] - m) < unit(8):
                    self.kind, self.i, self.c = "GRIP", i, c
                    self.push = Push(context, o)
                    return self.go(context)
        S = project(context, o, look(o, q["xy"][K]))
        d = np.linalg.norm(S - m, axis=1)
        i = int(np.argmin(d))
        if d[i] > unit(9):
            return None
        if event.alt and o.type == "CURVE":             # angle ou courbe
            paths = pen_points.read(o.data)
            pt = paths[q["id"]]["pts"][i]
            if (pt[1] - pt[0]).length + (pt[2] - pt[0]).length > 1e-5:
                pt[1], pt[2], pt[3] = pt[0].copy(), pt[0].copy(), False
            else:
                pen.smooth(paths[q["id"]], i)
            pen_points.write(o.data, paths)
            pen.keyed(context, o)
            sel["pts"] = {i}
            return {"FINISHED"}
        if event.shift:
            sel["pts"] ^= {i}
            context.area.tag_redraw()
            return {"FINISHED"}
        if i not in sel["pts"]:
            sel["pts"] = {i}
        self.kind, self.push = "PTS", Push(context, o)
        n, a, b = self.push.slot(q)
        if o.type == "CURVE":
            self.push.W[n][sorted(sel["pts"])] = 1
        else:                                           # entre un point tiré et le suivant, le trait accompagne en douceur
            s, total = way(q["xy"], q["closed"])
            X, Y = s[K], np.array([float(k in sel["pts"]) for k in range(len(K))])
            if q["closed"]:
                X, Y = np.concatenate([X, [total + X[0]]]), np.concatenate([Y, Y[:1]])
            j = np.clip(np.searchsorted(X, s, "right") - 1, 0, len(X) - 2)
            h = np.clip((s - X[j]) / np.maximum(X[j + 1] - X[j], 1e-9), 0, 1)
            self.push.W[n][a:b, 0] = Y[j] + (Y[j + 1] - Y[j]) * (.5 - .5 * np.cos(np.pi * h))
        return self.go(context)

    def seen(self, here):
        state["mouse"] = here

    def pull(self, context, event, x, y):
        state["drag"] = True
        if self.kind == "RECT":
            self.rect(context, x, y)
            return
        d = self.local(context, self.o, x, y) - self.p
        if event.shift:                                 # Maj : le plus grand des deux axes seulement
            d[np.abs(d) < np.abs(d).max()] = 0
        if self.kind == "GRIP":
            self.grip(d, event.alt)
        else:
            self.push.move(d)

    def drop(self, context):
        state.update(box=None, drag=False)
        if self.moved and self.push:
            self.push.done(context)
        elif not self.moved and self.kind == "RECT":
            forget()

    def undo(self, context):
        state.update(box=None, drag=False)
        if self.moved and self.push:
            self.push.restore()

    def rect(self, context, x, y):
        state["box"] = self.x, self.y, x, y
        now = chosen(context)
        if now:
            S = project(context, now[0], look(now[0], now[1]["xy"][points(*now)]))
            a, b = np.minimum((self.x, self.y), (x, y)), np.maximum((self.x, self.y), (x, y))
            sel["pts"] = self.keep | {int(i) for i in np.flatnonzero(((S >= a) & (S <= b)).all(1))}

    def grip(self, d, alone):
        """Tirer une poignée de Bézier ; Alt : l'autre côté ne suit plus"""
        s = sel["id"]
        out = [{"closed": q["closed"], "pts": [[*(v.copy() for v in p[:3]), p[3]] for p in q["pts"]]} for q in self.push.back]
        p, a, b, n = out[s]["pts"][self.i], *(v[self.i] for v in self.push.spin[s])
        p[self.c] += Vector(((a * d[0] + b * d[1]) / n / PX, (a * d[1] - b * d[0]) / n / PX, 0))
        o = 3 - self.c
        if alone:
            p[3] = False
        elif p[3] and (p[self.c] - p[0]).length > 1e-6:
            p[o] = p[0] - (p[self.c] - p[0]).normalized() * (p[o] - p[0]).length
        pen_points.write(self.o.data, out)


class AK_OT_reshape_key(bpy.types.Operator):
    "Modifier les lignes : touche"
    bl_idname = "nemo_kit.reshape_key"
    bl_label = "Modifier les lignes : touche"
    bl_options = {"REGISTER", "UNDO"}
    do: StringProperty()
    value: FloatProperty()

    def execute(self, context):
        wm, now = context.window_manager, chosen(context)
        if self.do == "SIZE":
            if wm.ak_line_mode == "MAGNET":
                wm.ak_line_radius *= self.value
            else:
                wm.ak_line_reach *= self.value
        elif self.do == "ALL" and now:
            sel["pts"] = set(range(len(points(*now))))
        elif self.do == "ESC":
            if now is None:
                return bpy.ops.nemo_kit.tool(tool="SELECT")
            sel["pts"] = set() if sel["pts"] else forget() or set()
        elif self.do == "DEL":
            if now is None:
                return {"PASS_THROUGH"}
            self.drop(context, *now)
        for a in reperes.partout(context):
            if a.type == "VIEW_3D":
                a.tag_redraw()
        return {"FINISHED"}

    def drop(self, context, o, q):
        """Points choisis : ils partent et la ligne se tend. Aucun : la ligne entière part"""
        pts = sorted(sel["pts"], reverse=True)
        if o.type == "CURVE":
            paths = pen_points.read(o.data)
            if pts and len(pts) < len(paths[q["id"]]["pts"]) - 1:
                for i in pts:
                    pen.remove_point(paths, q["id"], i)
            else:
                paths.pop(q["id"])
            if not paths:
                bpy.data.objects.remove(o)
            else:
                pen_points.write(o.data, paths)
                pen.keyed(context, o)
            forget()
            return
        h, K = Push(context, o), points(o, q)
        n, a, b = h.slot(q)
        dr = h.D[n][1]
        if pts and len(pts) < len(K) - 1:
            keep = [k for i, k in enumerate(K) if i not in pts]
            P, s, xy = places(dr), way(q["xy"], False)[0], q["xy"].copy()
            for i in pts:                               # seule la partie portée par le point enlevé se redresse
                lo, hi = max((k for k in keep if k < K[i]), default=None), min((k for k in keep if k > K[i]), default=None)
                if lo is not None and hi is not None:
                    t = ((s[lo:hi + 1] - s[lo]) / max(s[hi] - s[lo], 1e-9))[:, None]
                    xy[lo:hi + 1] = xy[lo] + (xy[hi] - xy[lo]) * t
            P[a:b, :2] = xy / PX
            dr.attributes["position"].data.foreach_set("vector", P.ravel())
            dr.tag_positions_changed()
            sel.update(pts=set(), knots=[])
        else:
            dr.remove_strokes(indices=[q["id"][1]])
            forget()
        h.done(context)


class AK_OT_reshape_hover(bpy.types.Operator):
    "Montre ce que fera le geste"
    bl_idname = "nemo_kit.reshape_hover"
    bl_label = "Modifier les lignes : survol"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if context.region_data and context.region.type == "WINDOW":
            x, y = event.mouse_region_x, event.mouse_region_y
            state["mouse"], state["hot"] = (x, y), None
            if context.window_manager.ak_line_mode == "POINTS" and in_comp(context.scene):
                h = under(context, x, y)
                state["hot"] = h and (h[0].name, *h[1:], event.oskey or event.ctrl)
            context.area.tag_redraw()
        return {"PASS_THROUGH"}


# ---------------------------------------------------------------- réglages et dessin
def options(lay, context):
    """En haut du volet Propriétés quand l'outil est en main"""
    wm = context.window_manager
    c = lay.column(align=True)
    c.row(align=True).prop(wm, "ak_line_mode", expand=True)
    if wm.ak_line_mode == "MAGNET":
        c.prop(wm, "ak_line_radius")
        if context.object and context.object.type == "CURVE":
            c.prop(wm, "ak_line_smooth")
        c.label(text="Sur la ligne choisie, sinon sur tout le calque")
    else:
        c.prop(wm, "ak_line_reach", slider=True)
    lay.separator()


def active(context):
    if context.mode != "OBJECT" or not in_comp(context.scene):
        return False
    t = context.workspace.tools.from_space_view3d_mode("OBJECT")
    return t is not None and t.idname == "ak.points"


def _draw():
    c = bpy.context
    try:
        if not active(c) or c.region_data is None or c.screen.is_animation_playing:
            return
        p, u, wm, m = Pen(), unit, c.window_manager, state["mouse"]
        line, white, dark = rgb(ACCENT_HI), rgb("FFFFFF"), rgb("10141C")
        now = chosen(c)
        hot = state["hot"]
        if hot and not state["drag"] and wm.ak_line_mode == "POINTS" and bpy.data.objects.get(hot[0]):       # la partie qui suivrait le geste
            o, q, k, t, whole = bpy.data.objects[hot[0]], *hot[1:]
            S = project(c, o, look(o, q["xy"]))
            s, total = way(q["xy"], q["closed"])
            j = min(k + 1, len(s) - 1)
            w = np.ones(len(s)) if whole else bell(far(s, s[k] + ((s[j] if j > k else total) - s[k]) * t, total, q["closed"]) / max(total * wm.ak_line_reach / 100, 1e-6))
            step = max(1, len(S) // 160)
            I = [*range(0, len(S) - 1, step), len(S) - 1]
            for a, b in zip(I, I[1:]):
                p.line([S[a], S[b]], line[:3] + (.18 + .7 * float(w[a] + w[b]) / 2,), u(1.2 + 2.4 * float(w[a] + w[b]) / 2))
        if now:
            o, q = now
            S = project(c, o, look(o, q["xy"]))
            step = max(1, len(S) // 200)
            p.line([*S[::step], S[-1]], line, u(1.4), closed=q["closed"])
            K = points(o, q)
            if o.type == "CURVE" and len(sel["pts"]) == 1:
                pt = pen_points.read(o.data)[q["id"]]["pts"][next(iter(sel["pts"]))]
                H = project(c, o, look(o, np.array([v[:2] for v in pt[:3]]) * PX))
                for n in (1, 2):
                    if (pt[n] - pt[0]).length > 1e-5:
                        p.line([H[0], H[n]], white[:3] + (.8,), u(1))
                        p.dot(*H[n], u(3.8), white, dark, u(1))
            for i, k in enumerate(K):
                on = i in sel["pts"]
                p.box(*S[k], u(4 if on else 3.5), u(4 if on else 3.5), line if on else white, 0 if o.type == "CURVE" else u(4), dark if on else line, u(1.3))
        o = now[0] if now else c.object
        if wm.ak_line_mode == "MAGNET" and m and able(o):
            r = np.linalg.norm(np.diff(project(c, o, [(0, 0), (wm.ak_line_radius, 0)]), axis=0))
            p.line(arc(*m, r, 0, 360, 48), dark[:3] + (.5,), u(2.6))
            p.line(arc(*m, r, 0, 360, 48), white, u(1.2))
            p.line(arc(*m, r / 2, 0, 360, 32), white[:3] + (.3,), u(1))
        if state["box"]:
            x0, y0, x1, y1 = state["box"]
            p.rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), line[:3] + (.14,))
            p.line([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], line, u(1), closed=True)
        p.flush()
    except ReferenceError:
        pass


ev = lambda t, v="PRESS", **m: {"type": t, "value": v, **m}
_k = lambda t, do, value=0.0, **m: ("nemo_kit.reshape_key", ev(t, **m), {"properties": [("do", do), ("value", value)]})
AK_T_points = type("AK_T_points", (bpy.types.WorkSpaceTool,), {
    "bl_space_type": "VIEW_3D", "bl_context_mode": "OBJECT", "bl_idname": "ak.points", "bl_label": "Modifier les lignes", "bl_description": "Tirer une ligne ou ses points", "bl_icon": "ops.generic.select", "bl_cursor": "DEFAULT", "bl_widget": None,
    "bl_keymap": (("nemo_kit.reshape", ev("LEFTMOUSE", any=True), None), ("nemo_kit.reshape_hover", ev("MOUSEMOVE", "ANY", any=True), None), _k("BACK_SPACE", "DEL"), _k("DEL", "DEL"), _k("ESC", "ESC"),
                  _k("A", "ALL", **{CMD: True}), _k("LEFT_BRACKET", "SIZE", .87), _k("RIGHT_BRACKET", "SIZE", 1.15))})
classes = (AK_OT_reshape, AK_OT_reshape_key, AK_OT_reshape_hover)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    W = bpy.types.WindowManager
    W.ak_line_mode = EnumProperty(name="Geste", items=MODES)
    W.ak_line_reach = FloatProperty(name="Portée", description="Jusqu'où la ligne suit quand on la tire, en part de sa longueur. Touches [ et ]", default=35, min=3, max=200, soft_max=100, subtype="PERCENTAGE", precision=0)
    W.ak_line_radius = FloatProperty(name="Rayon", description="Touches [ et ]", default=80, min=4, max=2000, soft_max=400, subtype="PIXEL", precision=0)
    W.ak_line_smooth = BoolProperty(name="Courbes lissées", description="Recalcule les poignées des points poussés pour garder une ligne souple", default=False)
    if not bpy.app.background:
        bpy.utils.register_tool(AK_T_points)
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
        bpy.utils.unregister_tool(AK_T_points)
    W = bpy.types.WindowManager
    del W.ak_line_mode, W.ak_line_reach, W.ak_line_radius, W.ak_line_smooth
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
