"""La plume, comme dans After. Clic : point d'angle. Glisser : courbe. Premier point : fermer. Sur le tracé : ajouter un point.
Un point ou une poignée se reprend en le glissant, sans changer d'outil. Alt : angle ou courbe. Cmd+clic : supprimer."""
import math
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector
from mathutils.geometry import interpolate_bezier
from .gfx import Pen
from .layers import add_layer, flat_material
from .style import ACCENT_HI, rgb
from .units import T, in_comp

cur = {"o": "", "s": -1}                                # tracé en cours : le prochain clic y ajoute un point
sel = {"o": "", "s": -1, "i": -1}                       # point choisi, dont les poignées se voient
mouse = None                                            # (x, y, geste possible)
_handle = None


# ---------------------------------------------------------------- lire et écrire un tracé
def read(cu):
    """[{"closed", "pts": [[point, poignée gauche, poignée droite, lisse], …]}, …]"""
    return [{"closed": sp.use_cyclic_u, "pts": [[p.co.copy(), p.handle_left.copy(), p.handle_right.copy(), p.handle_left_type == "ALIGNED"] for p in sp.bezier_points]}
            for sp in cu.splines if sp.type == "BEZIER"]


def write(cu, paths):
    same = [len(sp.bezier_points) for sp in cu.splines] == [len(q["pts"]) for q in paths]
    if not same:
        cu.splines.clear()
        for q in paths:
            cu.splines.new("BEZIER").bezier_points.add(len(q["pts"]) - 1)
    for sp, q in zip(cu.splines, paths):
        sp.use_cyclic_u = q["closed"]
        for p, (co, hl, hr, smooth) in zip(sp.bezier_points, q["pts"]):
            p.handle_left_type = p.handle_right_type = "ALIGNED" if smooth else "FREE"
            p.co, p.handle_left, p.handle_right, p.radius = co, hl, hr, 0
    cu.update_tag()


def shape(context):
    """La forme sur laquelle la plume travaille : celle qui est choisie"""
    o = context.object
    return o if o and o.type == "CURVE" and o.get("ak_calque") and o.select_get() and not o.hide_select and context.mode == "OBJECT" else None


def local(context, o, x, y):
    """Le point sous la souris, dans le repère du calque (même tourné en 3D)"""
    r, r3, m = context.region, context.region_data, o.matrix_world.inverted()
    a = m @ region_2d_to_origin_3d(r, r3, (x, y))
    d = m.to_3x3() @ region_2d_to_vector_3d(r, r3, (x, y))
    p = a + d * (-a.z / d.z) if abs(d.z) > 1e-7 else a
    return Vector((p.x, p.y, 0))


def screen(region, r3, o, co):
    return location_3d_to_region_2d(region, r3, o.matrix_world @ co) or Vector((-9999, -9999))


def segments(q):
    P = q["pts"]
    n = len(P)
    return [(i, (i + 1) % n) for i in range(n if q["closed"] and n > 1 else n - 1)]


# ---------------------------------------------------------------- ce qu'il y a sous la souris
def hit(context, mx, my):
    """(geste, tracé, point, détail) : HL et HR poignées, PT point, CLOSE, SEG tracé, NEW"""
    o, m, u = shape(context), Vector((mx, my)), T().px(1) if T() else 1
    if o is None:
        return "NEW", -1, -1, None
    at = lambda co: screen(context.region, context.region_data, o, co)
    paths = read(o.data)
    if sel["o"] == o.name and sel["s"] < len(paths) and 0 <= sel["i"] < len(paths[sel["s"]]["pts"]):
        co, hl, hr, _s = paths[sel["s"]]["pts"][sel["i"]]
        for k, h in (("HR", hr), ("HL", hl)):
            if (h - co).length > 1e-5 and (at(h) - m).length < 8 * u:
                return k, sel["s"], sel["i"], None
    best = None
    for s, q in enumerate(paths):
        for i, p in enumerate(q["pts"]):
            d = (at(p[0]) - m).length
            if d < 9 * u and (best is None or d < best[0]):
                best = d, s, i
    if best:
        _d, s, i = best
        q = paths[s]
        if cur["o"] == o.name and cur["s"] == s and not q["closed"] and i == 0 and len(q["pts"]) > 1:
            return "CLOSE", s, 0, None
        return "PT", s, i, None
    for s, q in enumerate(paths):
        for a, b in segments(q):
            A, B = q["pts"][a], q["pts"][b]
            pts = [at(v) for v in interpolate_bezier(A[0], A[2], B[1], B[0], 25)]
            for j, (v, w) in enumerate(zip(pts, pts[1:])):
                e = w - v
                f = max(0, min(1, (m - v).dot(e) / max(e.dot(e), 1e-9)))
                if (v + e * f - m).length < 5 * u:
                    return "SEG", s, a, max(.02, min(.98, (j + f) / 24))
    return "NEW", -1, -1, None


def insert(q, a, t):
    """Ajoute un point sur le tracé sans changer sa forme"""
    b = (a + 1) % len(q["pts"])
    A, B = q["pts"][a], q["pts"][b]
    p0, p1, p2, p3 = A[0], A[2], B[1], B[0]
    if (p1 - p0).length < 1e-6 and (p2 - p3).length < 1e-6:                # segment droit : point d'angle
        c = p0.lerp(p3, t)
        q["pts"].insert(a + 1, [c, c.copy(), c.copy(), False])
        return a + 1
    m, n, o = p0.lerp(p1, t), p1.lerp(p2, t), p2.lerp(p3, t)
    d, e = m.lerp(n, t), n.lerp(o, t)
    A[2], B[1] = m, o
    q["pts"].insert(a + 1, [d.lerp(e, t), d, e, True])
    return a + 1


def smooth(q, i):
    """Poignées calculées d'après les voisins"""
    P, n = q["pts"], len(q["pts"])
    a = P[i - 1] if i or q["closed"] else P[i]
    b = P[(i + 1) % n] if i < n - 1 or q["closed"] else P[i]
    p = P[i]
    d = b[0] - a[0]
    if d.length > 1e-6:
        d.normalize()
        p[1], p[2], p[3] = p[0] - d * ((p[0] - a[0]).length / 3), p[0] + d * ((b[0] - p[0]).length / 3), True


def new_layer(context, src=None):
    cu = bpy.data.curves.new("Forme", "CURVE")
    cu.dimensions, cu.fill_mode, cu.resolution_u = "2D", "NONE" if src else "BOTH", 24
    o = add_layer(context, bpy.data.objects.new("Forme", cu), flat_material("Forme", (.8, .8, .8)))
    o["ak_trace"] = 0.0
    if src:
        o["ak_roto"] = src.name
    return o


def finish(op, context, o=None):
    """Range la forme quand on quitte la plume : masque posé, tracé ouvert rendu visible, essai vide enlevé"""
    o = o or context.object
    cur.update(o="", s=-1)
    if o is None or o.type != "CURVE" or not o.get("ak_calque"):
        return
    src = context.scene.objects.get(o.get("ak_roto", ""))
    paths = [q for q in read(o.data) if len(q["pts"]) > 1]
    if "ak_roto" in o:
        big = [q for q in paths if len(q["pts"]) > 2]
        if src is None or not big:
            bpy.data.objects.remove(o)
            sel.update(o="", s=-1, i=-1)
            op.report({"INFO"}, "Il faut au moins trois points pour un masque")
            if src:
                from .tools import focus
                focus(context, src)
            return
        for q in big:
            q["closed"] = True
        write(o.data, big)
        mask(op, context, o, src)
        return
    if not paths:
        if o.get("ak_neuve") or not o.data.splines:
            bpy.data.objects.remove(o)
            sel.update(o="", s=-1, i=-1)
        return
    if len(paths) != len(o.data.splines):
        write(o.data, paths)
    if o.get("ak_neuve"):
        del o["ak_neuve"]
        from . import fx
        if not any(q["closed"] for q in paths) and not fx.stack(o):       # un tracé ouvert n'a pas de surface : on lui donne un contour
            fx.add(context, o, "stroke")
            fx.rebuild(o)
            op.report({"INFO"}, "Tracé ouvert : un Contour le rend visible, à régler dans Options d'effet")


def mask(op, context, o, src):
    from .tools import cut
    del o["ak_roto"]
    if "ak_neuve" in o:
        del o["ak_neuve"]
    o.data.fill_mode = "BOTH"
    cut(op, context, src, o)


# ---------------------------------------------------------------- à la souris
class AK_OT_pen(bpy.types.Operator):
    "Plume. Clic : angle. Glisser : courbe. Premier point : fermer. Sur le tracé : ajouter un point. Alt : angle ou courbe. Cmd+clic : supprimer"
    bl_idname = "nemo_kit.pen"
    bl_label = "Plume"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        from .units import comp_view
        if not comp_view(context) or context.mode != "OBJECT":
            return {"PASS_THROUGH"}
        mx, my = event.mouse_region_x, event.mouse_region_y
        self.x, self.y, self.moved, self.space, self.fresh = mx, my, False, None, False
        self.kind, self.s, self.i, more = hit(context, mx, my)
        self.o = shape(context)
        cmd = event.oskey or event.ctrl
        if self.kind == "NEW":
            self.start(context)
        paths = read(self.o.data)
        self.back = [{"closed": q["closed"], "pts": [[*(v.copy() for v in p[:3]), p[3]] for p in q["pts"]]} for q in paths]
        p = local(context, self.o, mx, my)
        if self.kind == "NEW":
            if cur["o"] != self.o.name or not 0 <= cur["s"] < len(paths):
                paths.append({"closed": False, "pts": []})
                cur.update(o=self.o.name, s=len(paths) - 1)
            self.s = cur["s"]
            P = paths[self.s]["pts"]
            if event.shift and P:                       # Maj : aligné à 45° sur le point d'avant
                p = snap(P[-1][0], p)
            P.append([p, p.copy(), p.copy(), False])
            self.i = len(P) - 1
        elif self.kind == "CLOSE":
            paths[self.s]["closed"] = True
            cur.update(o="", s=-1)
        elif self.kind == "SEG":
            self.i = insert(paths[self.s], self.i, more)
            self.kind = "PT"
            cur.update(o="", s=-1) if paths[self.s]["closed"] else None
        elif self.kind == "PT" and cmd:
            return self.delete(context, paths)
        elif self.kind == "PT":
            q = paths[self.s]
            end = not q["closed"] and self.i in (0, len(q["pts"]) - 1)
            if end and cur["o"] != self.o.name and not event.alt:          # bout d'un tracé ouvert : on le reprend
                if self.i == 0:
                    q["pts"] = [[a, c, b, s] for a, b, c, s in reversed(q["pts"])]
                    self.i = len(q["pts"]) - 1
                cur.update(o=self.o.name, s=self.s)
            if event.alt:
                pt = q["pts"][self.i]
                if (pt[1] - pt[0]).length + (pt[2] - pt[0]).length > 1e-5:
                    pt[1], pt[2], pt[3] = pt[0].copy(), pt[0].copy(), False
                else:
                    smooth(q, self.i)
                self.kind = "PULL"
        sel.update(o=self.o.name, s=self.s, i=self.i)
        self.base = [*(v.copy() for v in paths[self.s]["pts"][self.i][:3]), paths[self.s]["pts"][self.i][3]]
        self.at = local(context, self.o, mx, my)
        write(self.o.data, paths)
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def start(self, context):
        """Nouveau point hors de tout tracé : sur la forme choisie, en masque sur l'image choisie, ou sur un nouveau calque"""
        from .blending import image_node
        if self.o is None:
            a = context.object
            src = a if a and a.select_get() and len(context.selected_objects) == 1 and image_node(a) and not a.hide_select else None
            self.o, self.fresh = new_layer(context, src), True
            self.o["ak_neuve"] = True
            if src is None:
                from .shape_look import dress
                dress(self.o)
            self.o.location.z = 0
            cur.update(o="", s=-1)

    def delete(self, context, paths):
        remove_point(paths, self.s, self.i)
        sel.update(o="", s=-1, i=-1)
        if not paths:
            bpy.data.objects.remove(self.o)
        else:
            write(self.o.data, paths)
            keyed(context, self.o)
        cur.update(o="", s=-1) if cur["s"] >= len(paths) else None
        context.area.tag_redraw()
        return {"FINISHED"}

    def modal(self, context, event):
        global mouse
        mx, my = event.mouse_region_x, event.mouse_region_y
        if event.type == "SPACE":                       # Espace pendant le glissé : déplace le point au lieu de tirer la courbe
            self.space = (local(context, self.o, mx, my), [v.copy() for v in read(self.o.data)[self.s]["pts"][self.i][:3]]) if event.value == "PRESS" and self.space is None else self.space if event.value == "PRESS" else None
            return {"RUNNING_MODAL"}
        if event.type == "MOUSEMOVE":
            if not self.moved and math.hypot(mx - self.x, my - self.y) < 4:
                return {"RUNNING_MODAL"}
            self.moved = True
            mouse = mx, my, "DRAG"
            self.drag(context, event, local(context, self.o, mx, my))
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            if self.kind == "CLOSE" and "ak_roto" in self.o:
                src = context.scene.objects.get(self.o["ak_roto"])
                if src and len(read(self.o.data)[self.s]["pts"]) > 2:
                    mask(self, context, self.o, src)
            elif self.kind == "CLOSE" and "ak_neuve" in self.o:
                del self.o["ak_neuve"]
            keyed(context, self.o)
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            sel.update(o="", s=-1, i=-1)
            if self.fresh:
                bpy.data.objects.remove(self.o)
                cur.update(o="", s=-1)
            else:
                write(self.o.data, self.back)
                if cur["s"] >= len(self.back):
                    cur.update(o="", s=-1)
            context.area.tag_redraw()
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}

    def drag(self, context, event, p):
        paths = read(self.o.data)
        pt = paths[self.s]["pts"][self.i]
        if self.space:
            d = p - self.space[0]
            pt[0], pt[1], pt[2] = (v + d for v in self.space[1])
        elif self.kind == "PT":
            p = snap(self.at, p) if event.shift else p
            pt[0], pt[1], pt[2] = (v + p - self.at for v in self.base[:3])
        elif self.kind in ("HL", "HR"):
            a, b = (1, 2) if self.kind == "HL" else (2, 1)
            pt[a] = snap(pt[0], p) if event.shift else p
            if event.alt:                               # Alt : casse la tangente, l'autre côté ne bouge plus
                pt[3] = False
            elif self.base[3] and pt[3]:
                d = pt[a] - pt[0]
                if d.length > 1e-6:
                    pt[b] = pt[0] - d.normalized() * (self.base[b] - self.base[0]).length
        else:                                           # NEW, CLOSE, PULL : tire deux poignées symétriques
            h = snap(pt[0], p) if event.shift else p
            pt[2], pt[3] = h, not event.alt
            if not event.alt:
                pt[1] = pt[0] * 2 - h
        write(self.o.data, paths)


def snap(a, p):
    """Ramène la direction de a vers p au multiple de 45° le plus proche"""
    d = p - a
    if d.length < 1e-9:
        return p
    t = round(math.atan2(d.y, d.x) / (math.pi / 4)) * math.pi / 4
    u = Vector((math.cos(t), math.sin(t), 0))
    return a + u * d.dot(u)


def remove_point(paths, s, i):
    q = paths[s]
    q["pts"].pop(i)
    if len(q["pts"]) < 3:
        q["closed"] = False
    if not q["pts"]:
        paths.pop(s)


def keyed(context, o):
    from . import trace
    trace.edited(context, o)


class AK_OT_pen_hover(bpy.types.Operator):
    "Montre ce que fera le clic"
    bl_idname = "nemo_kit.pen_hover"
    bl_label = "Plume : survol"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        global mouse
        if context.region_data and context.region.type == "WINDOW":
            x, y = event.mouse_region_x, event.mouse_region_y
            k = hit(context, x, y)[0]
            if k == "PT" and (event.oskey or event.ctrl):
                k = "DEL"
            elif k == "PT" and event.alt:
                k = "TURN"
            mouse = x, y, k
            context.area.tag_redraw()
        return {"PASS_THROUGH"}


class AK_OT_pen_key(bpy.types.Operator):
    "Plume : supprimer le point choisi, finir le tracé ou quitter"
    bl_idname = "nemo_kit.pen_key"
    bl_label = "Plume : touche"
    bl_options = {"REGISTER", "UNDO"}
    do: bpy.props.StringProperty()

    def execute(self, context):
        o = shape(context)
        if self.do == "DEL":
            paths = read(o.data) if o else []
            if o is None or sel["o"] != o.name or not 0 <= sel["s"] < len(paths) or not 0 <= sel["i"] < len(paths[sel["s"]]["pts"]):
                return {"PASS_THROUGH"}
            s, i = sel["s"], sel["i"]
            remove_point(paths, s, i)
            gone = s >= len(paths) or len(paths) < len(o.data.splines)
            if paths:
                write(o.data, paths)
                keyed(context, o)
                sel.update(i=max(0, i - 1)) if not gone else sel.update(o="", s=-1, i=-1)
            else:
                bpy.data.objects.remove(o)
                sel.update(o="", s=-1, i=-1)
            if gone:
                cur.update(o="", s=-1)
        elif cur["o"]:                                  # Entrée ou Échap : tracé fini, le clic suivant commence un autre calque
            finish(self, context, bpy.data.objects.get(cur["o"]))
            sel.update(o="", s=-1, i=-1)
            for x in context.selected_objects:
                x.select_set(False)
        else:
            return bpy.ops.nemo_kit.tool(tool="SELECT")
        context.area.tag_redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- dessin sur la compo
def active(context):
    if context.mode != "OBJECT" or not in_comp(context.scene):
        return False
    t = context.workspace.tools.from_space_view3d_mode("OBJECT")
    return t is not None and t.idname in ("ak.pen", "ak.roto")


def _draw():
    c = bpy.context
    try:
        if not active(c) or c.region_data is None:
            return
        o, u, p = shape(c), T().px if T() else (lambda v: v), Pen()
        line, white, dark = rgb(ACCENT_HI), rgb("FFFFFF"), rgb("10141C")
        if o:
            at = lambda co: screen(c.region, c.region_data, o, co)
            paths = read(o.data)
            for s, q in enumerate(paths):
                for a, b in segments(q):
                    A, B = q["pts"][a], q["pts"][b]
                    flat = (A[2] - A[0]).length + (B[1] - B[0]).length < 1e-6
                    p.line([at(v) for v in interpolate_bezier(A[0], A[2], B[1], B[0], 2 if flat else 25)], line, u(1.4))
            drawing = cur["o"] == o.name and cur["s"] < len(paths) and paths[cur["s"]]["pts"]
            if drawing and mouse and mouse[2] in ("NEW", "CLOSE"):        # élastique jusqu'à la souris
                A = drawing[-1]
                m = drawing[0][0] if mouse[2] == "CLOSE" else local(c, o, mouse[0], mouse[1])
                h = drawing[0][1] if mouse[2] == "CLOSE" else m
                p.line([at(v) for v in interpolate_bezier(A[0], A[2], h, m, 25)], line[:3] + (.5,), u(1.2))
            if sel["o"] == o.name and sel["s"] < len(paths) and 0 <= sel["i"] < len(paths[sel["s"]]["pts"]):
                co, hl, hr, _s = paths[sel["s"]]["pts"][sel["i"]]
                for h in (hl, hr):
                    if (h - co).length > 1e-5:
                        p.line([at(co), at(h)], white[:3] + (.8,), u(1))
                        p.dot(*at(h), u(3.6), white, dark, u(1))
            for s, q in enumerate(paths):
                for i, pt in enumerate(q["pts"]):
                    on = (sel["o"], sel["s"], sel["i"]) == (o.name, s, i)
                    x, y = at(pt[0])
                    p.box(x, y, u(3.6), u(3.6), line if on else white, 0, dark if on else line, u(1.2))
            if mouse and mouse[2] == "CLOSE":
                p.dot(*at(paths[cur["s"]]["pts"][0][0]), u(8), (0, 0, 0, 0), white, u(1.5))
        if mouse and mouse[2] in ("SEG", "DEL", "TURN"):                  # petit signe à côté du curseur
            x, y = mouse[0] + u(13), mouse[1] - u(13)
            p.dot(x, y, u(7), dark[:3] + (.85,))
            if mouse[2] == "TURN":
                p.line([(x - u(3.5), y - u(2)), (x, y + u(2.5)), (x + u(3.5), y - u(2))], white, u(1.5))
            else:
                p.line([(x - u(3.5), y), (x + u(3.5), y)], white, u(1.5))
                if mouse[2] == "SEG":
                    p.line([(x, y - u(3.5)), (x, y + u(3.5))], white, u(1.5))
        p.flush()
    except ReferenceError:
        pass


def _tool(k, label, tip):
    ev = lambda t, v="PRESS", **m: {"type": t, "value": v, **m}
    return type("AK_T_" + k, (bpy.types.WorkSpaceTool,), {
        "bl_space_type": "VIEW_3D", "bl_context_mode": "OBJECT", "bl_idname": "ak." + k, "bl_label": label, "bl_description": tip, "bl_icon": "ops.generic.select", "bl_cursor": "PAINT_CROSS", "bl_widget": None,
        "bl_keymap": (("nemo_kit.pen", ev("LEFTMOUSE", any=True), None), ("nemo_kit.pen_hover", ev("MOUSEMOVE", "ANY", any=True), None),
                      *((("nemo_kit.pen_key", ev(t), {"properties": [("do", d)]})) for t, d in (("BACK_SPACE", "DEL"), ("DEL", "DEL"), ("RET", "END"), ("ESC", "END"))))})


TOOLS = [_tool("pen", "Plume", "Dessiner une forme point par point"), _tool("roto", "Roto à la main", "Détourer une image à la plume")]
classes = (AK_OT_pen, AK_OT_pen_hover, AK_OT_pen_key)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        for t in TOOLS:
            bpy.utils.register_tool(t)
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
        for t in reversed(TOOLS):
            bpy.utils.unregister_tool(t)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
