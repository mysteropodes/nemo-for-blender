"""La plume de contour progressif : on tire le bord d'un masque ou d'une forme, à l'endroit voulu, pour y adoucir plus ou moins le fondu.
Clic sur le tracé : un point de plus, à tirer. Vers l'extérieur ou vers l'intérieur. Alt : tout le tour. Cmd+clic : bord net à cet endroit."""
import math
import bpy
from mathutils import Vector
from mathutils.geometry import interpolate_bezier
from . import fx, fx_pile, masques, pen
from .caches import live, target
from .comp import PX
from .gfx import Pen, text, width
from .outil_actif import current
from .pen_points import insert, read, segments, write
from .plume_masque import WAY, used
from .reperes import T, in_comp
from .style import ACCENT_HI, rgb

mouse = None                                            # (x, y, geste possible, tracé, point)
sel = {"o": "", "s": -1, "i": -1}                       # point choisi : Suppr lui rend un bord net
_handle = None


def shape(context):
    """La forme dont on règle le bord : celle qui est choisie, ou le masque de l'image choisie"""
    o = pen.shape(context)
    if o is not None:
        q = masques.chosen(o)[1]                        # une forme qui a des masques : le masque choisi d'abord
        o = q.obj if q else o
    if o is None and context.mode == "OBJECT" and context.object and context.object.select_get():
        o = next((x for x in (target(q) for q in live(context.object)) if isinstance(x, bpy.types.Object) and x.type == "CURVE" and not x.hide_select), None)
    return o if o and any(sp.type == "BEZIER" and sp.use_cyclic_u for sp in o.data.splines) else None


def normals(q):
    """Vers l'extérieur, en chaque point du tracé"""
    P, n = q["pts"], len(q["pts"])
    area = sum(P[i][0].x * P[(i + 1) % n][0].y - P[(i + 1) % n][0].x * P[i][0].y for i in range(n))
    out = []
    for i, (co, hl, hr, _s) in enumerate(P):
        a = co - hl if (co - hl).length > 1e-6 else co - P[i - 1][0]
        b = hr - co if (hr - co).length > 1e-6 else P[(i + 1) % n][0] - co
        d = a.normalized() + b.normalized()
        d = d.normalized() if d.length > 1e-6 else Vector((-a.y, a.x, 0)).normalized()
        out.append(Vector((d.y, -d.x, 0)) * (1 if area >= 0 else -1))
    return out


def far(q, i, N=None):
    """L'endroit où le fondu s'arrête, en face du point i"""
    return q["pts"][i][0] + (N or normals(q))[i] * (q["plume"][i] / WAY / PX)


def hit(context, mx, my):
    """(geste, tracé, point, détail) : END bout du fondu, PT point du tracé, SEG tracé, "" rien"""
    o, m, u = shape(context), Vector((mx, my)), T().px(1) if T() else 1
    if o is None:
        return "", -1, -1, 0
    at, best = (lambda co: pen.screen(context.region, context.region_data, o, co)), None
    paths = read(o.data)
    for s, q in enumerate(paths):
        N = normals(q) if q["closed"] and len(q["pts"]) > 1 else None
        for i in range(len(q["pts"])) if N else ():
            for k, co in (("END", far(q, i, N)), ("PT", q["pts"][i][0])):
                d = (at(co) - m).length
                if (k == "PT" or q["plume"][i]) and d < 10 * u and (best is None or d < best[0]):
                    best = d, k, s, i
    if best:
        return *best[1:], 0
    for s, q in enumerate(paths):
        for a, b in segments(q) if q["closed"] else ():
            A, B = q["pts"][a], q["pts"][b]
            pts = [at(v) for v in interpolate_bezier(A[0], A[2], B[1], B[0], 25)]
            for j, (v, w) in enumerate(zip(pts, pts[1:])):
                e = w - v
                f = max(0, min(1, (m - v).dot(e) / max(e.dot(e), 1e-9)))
                if (v + e * f - m).length < 7 * u:
                    return "SEG", s, a, max(.02, min(.98, (j + f) / 24))
    return "", -1, -1, 0


def rebuild(context, o):
    """Le bord change de nature : la forme, et les images qu'elle découpe"""
    from .mattes_image import users
    fx.rebuild(o)
    for x in users(context.scene, o):
        fx.rebuild(x)


class AK_OT_plume(bpy.types.Operator):
    "Contour progressif à largeur variable. Tirer le tracé vers l'extérieur ou l'intérieur. Alt : tout le tour. Cmd+clic : bord net ici"
    bl_idname = "nemo_kit.plume"
    bl_label = "Plume de contour progressif"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        from .reperes import comp_view
        if not comp_view(context) or context.mode != "OBJECT":
            return {"PASS_THROUGH"}
        o = shape(context)
        kind, self.s, self.i, t = hit(context, event.mouse_region_x, event.mouse_region_y)
        if o is None or not kind:
            self.report({"INFO"}, "Choisir d'abord un masque ou une forme fermée" if o is None else "Cliquer sur le tracé, puis tirer")
            return {"CANCELLED"}
        self.o, self.back, self.had = o, read(o.data), used(o)
        paths = read(o.data)
        if kind == "SEG":
            self.i = insert(paths[self.s], self.i, t)
        if event.oskey or event.ctrl:
            paths[self.s]["plume"][self.i] = 0.0
        self.paths, self.was = paths, paths[self.s]["plume"][self.i]
        self.start = pen.local(context, o, event.mouse_region_x, event.mouse_region_y)
        sel.update(o=o.name, s=self.s, i=self.i)
        self.new = None if any(q[1] == "mask" for q in fx_pile.stack(o)) else fx.add(context, o, "mask")
        self.put()
        if event.oskey or event.ctrl:
            return self.done(context)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def put(self):
        write(self.o.data, self.paths)
        if used(self.o) != self.had:                    # première largeur, ou plus aucune : les nœuds ne sont pas les mêmes
            self.had = not self.had
            rebuild(bpy.context, self.o)

    def done(self, context):
        pen.keyed(context, self.o)
        context.area.tag_redraw()
        return {"FINISHED"}

    def modal(self, context, event):
        global mouse
        if event.type == "MOUSEMOVE":
            q = self.paths[self.s]
            d = pen.local(context, self.o, event.mouse_region_x, event.mouse_region_y) - self.start
            w = (d.dot(normals(q)[self.i]) * PX + self.was / WAY)
            w = round(w / 10) * 10 if event.shift else w
            w = 0.0 if abs(w) < 1 else w
            for i in range(len(q["plume"])) if event.alt else (self.i,):
                q["plume"][i] = w * WAY
            mouse = event.mouse_region_x, event.mouse_region_y, "DRAG", self.s, self.i
            self.put()
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            mouse = None
            return self.done(context)
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self.paths, mouse = self.back, None
            self.put()
            if self.new is not None:                    # l'effet Masque n'était là que pour ce geste
                fx.save(self.o, [q for q in fx_pile.stack(self.o) if q[0] != self.new])
                fx.drop(self.o, self.new)
            context.area.tag_redraw()
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class AK_OT_plume_hover(bpy.types.Operator):
    "Montre ce que fera le clic"
    bl_idname = "nemo_kit.plume_hover"
    bl_label = "Plume de contour progressif : survol"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        global mouse
        if context.region_data and context.region.type == "WINDOW":
            x, y = event.mouse_region_x, event.mouse_region_y
            k, s, i, _t = hit(context, x, y)
            mouse = x, y, "DEL" if k in {"PT", "END"} and (event.oskey or event.ctrl) else k, s, i
            context.area.tag_redraw()
        return {"PASS_THROUGH"}


class AK_OT_plume_key(bpy.types.Operator):
    "Bord net au point choisi, ou retour à la sélection"
    bl_idname = "nemo_kit.plume_key"
    bl_label = "Plume de contour progressif : touche"
    bl_options = {"REGISTER", "UNDO"}
    do: bpy.props.StringProperty()

    def execute(self, context):
        if self.do != "DEL":
            return bpy.ops.nemo_kit.tool(tool="SELECT")
        o = shape(context)
        paths = read(o.data) if o else []
        if o is None or sel["o"] != o.name or not 0 <= sel["s"] < len(paths) or not 0 <= sel["i"] < len(paths[sel["s"]]["pts"]):
            return {"CANCELLED"}                        # rien à enlever : surtout pas le calque
        had = used(o)
        paths[sel["s"]]["plume"][sel["i"]] = 0.0
        write(o.data, paths)
        if had and not used(o):
            rebuild(context, o)
        pen.keyed(context, o)
        context.area.tag_redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- dessin sur la compo
def _dashes(p, pts, c, w, u):
    """Un trait en pointillé de longueur égale à l'écran"""
    on, left, run = True, 5 * u, [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = (b - a).length
        at = 0.0
        while d - at > left:
            at += left
            m = a.lerp(b, at / d)
            if on:
                p.line([*run, m], c, w)
            on, left, run = not on, (3.5 if on else 5) * u, [m]
        left -= d - at
        run.append(b)
    if on and len(run) > 1:
        p.line(run, c, w)


def edge(q, N):
    """Le bout du fondu, tout le long du tracé"""
    out = []
    for a, b in segments(q):
        A, B = q["pts"][a], q["pts"][b]
        L = interpolate_bezier(A[0], A[2], B[1], B[0], 17)
        for j, v in enumerate(L):
            n = N[a].lerp(N[b], j / 16)
            out.append(v + (n.normalized() if n.length > 1e-6 else n) * ((q["plume"][a] + (q["plume"][b] - q["plume"][a]) * j / 16) / WAY / PX))
    return out


def _draw():
    c = bpy.context
    try:
        if c.mode != "OBJECT" or c.region_data is None or not in_comp(c.scene) or current(c) != "FEATHER":
            return
        o = shape(c)
        if o is None:
            return
        u, p, line, white, dark = T().px if T() else (lambda v: v), Pen(), rgb(ACCENT_HI), rgb("FFFFFF"), rgb("10141C")
        at, note = (lambda co: pen.screen(c.region, c.region_data, o, co)), None
        for s, q in enumerate(read(o.data)):
            if not q["closed"] or len(q["pts"]) < 2:
                continue
            N = normals(q)
            for a, b in segments(q):
                A, B = q["pts"][a], q["pts"][b]
                p.line([at(v) for v in interpolate_bezier(A[0], A[2], B[1], B[0], 25)], line, u(1.4))
            if any(q["plume"]):
                _dashes(p, [at(v) for v in edge(q, N)], white[:3] + (.85,), u(1.2), u(1))
            for i, pt in enumerate(q["pts"]):
                on = (sel["o"], sel["s"], sel["i"]) == (o.name, s, i)
                (x, y), hot = at(pt[0]), mouse and mouse[2] in {"PT", "END", "DEL", "DRAG"} and mouse[3:5] == (s, i)
                if q["plume"][i]:
                    e = at(far(q, i, N))
                    p.line([(x, y), e], white[:3] + (.6,), u(1))
                    p.dot(*e, u(5 if hot else 4), line if on else white, dark, u(1.2))
                p.box(x, y, u(3.2), u(3.2), line if on else white, 0, dark if on else line, u(1.2))
                if hot and mouse[2] != "PT" or hot and q["plume"][i]:
                    note = f"{q['plume'][i] / WAY:+.0f} px"
        if mouse and mouse[2] in {"SEG", "DEL"}:
            x, y = mouse[0] + u(13), mouse[1] - u(13)
            p.dot(x, y, u(7), dark[:3] + (.85,))
            p.line([(x - u(3.5), y), (x + u(3.5), y)], white, u(1.5))
            if mouse[2] == "SEG":
                p.line([(x, y - u(3.5)), (x, y + u(3.5))], white, u(1.5))
        if note:
            x, y, w = mouse[0] + u(16), mouse[1] - u(26), width(note, u(11))
            p.rect(x - u(6), y - u(5), x + w + u(6), y + u(13), dark[:3] + (.9,), u(4))
        p.flush()
        if note:
            text(x, y, note, u(11), white)
    except ReferenceError:
        pass


ev = lambda t, v="PRESS", **m: {"type": t, "value": v, **m}


class AK_T_feather(bpy.types.WorkSpaceTool):
    bl_space_type, bl_context_mode, bl_idname, bl_label = "VIEW_3D", "OBJECT", "ak.feather", "Plume de contour progressif"
    bl_description, bl_icon, bl_cursor, bl_widget = "Adoucir le bord d'un masque, plus ou moins selon l'endroit", "ops.generic.select", "PAINT_CROSS", None
    bl_keymap = (("nemo_kit.plume", ev("LEFTMOUSE", any=True), None), ("nemo_kit.plume_hover", ev("MOUSEMOVE", "ANY", any=True), None),
                 *(("nemo_kit.plume_key", ev(t), {"properties": [("do", d)]}) for t, d in (("BACK_SPACE", "DEL"), ("DEL", "DEL"), ("RET", "END"), ("ESC", "END"))))


classes = (AK_OT_plume, AK_OT_plume_hover, AK_OT_plume_key)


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
