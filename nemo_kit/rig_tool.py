"""Shapper à la souris : poser des pins, les bouger, plier un bras à deux os, pousser les points du tracé, régler les influences. Et le volet qui va avec."""
import math
import bpy
import numpy as np
from bpy.props import EnumProperty, FloatProperty
from mathutils import Vector
from . import lignes_prises, reperes, rig, rig_math as rm, rig_paint, rig_shape
from .cage import PARTS
from .comp import PX
from .gfx import Pen, arc, text, width
from .rig_choix import at, nearest, pick, picked, unit, verts
from .rig_prise import active, flip, frame, grip, handle, key, layer, limb, state, straighten, under
from .rig_volet import MODES
from .style import rgb
from .tirer import Pull

COLORS = ("4F8CFF", "FF9F45", "3DDC97", "FF5D8F", "B78CFF", "FFD84D")
_handle = None


class AK_OT_rig_tool(Pull, bpy.types.Operator):
    "Shapper : poser et bouger les pins"
    bl_idname = "nemo_kit.rig_tool"
    bl_label = "Shapper"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        from .reperes import comp_view
        from . import outil_actif, tools, vue_prise
        if not comp_view(context) or context.mode != "OBJECT":
            return {"PASS_THROUGH"}
        x, y, mode = event.mouse_region_x, event.mouse_region_y, context.window_manager.ak_rig_mode
        self.x, self.y, self.moved, self.kind, self.L = x, y, False, None, []
        self.o = o = layer(context)
        cmd = event.oskey or event.ctrl
        if o is None:
            u = tools.under(context, vue_prise.on_plane(context, x, y), rig.KINDS)
            if u is None or not rig.able(u):
                self.report({"INFO"}, "Cliquer sur une forme, un texte, une image ou un dessin")
                return {"CANCELLED"}
            outil_actif.focus(context, u)
            self.o = o = u
            if mode != "PIN":
                return {"FINISHED"}
        self.p = under(context, o, x, y)
        L = rig.pins(o)
        P = rig.now(o, L)[0] if L else []
        if mode == "MAGNET":
            return self.magnet(context)
        if cmd and L:                                   # les influences du pin choisi
            V, _A = verts(o)
            i = nearest(context, o, rig.bent(o, V)[0], x, y, 12) if len(V) else None
            c = next(iter(picked(o)[-1:]), None)
            if i is not None:
                state["vert"] = o.name, i
                if c:
                    self.kind, self.i, self.c = "WEIGHT", i, L.index(c)
                    self.w = rig.matrix(o, V, L)[i]
                    return self.go(context)
            return {"FINISHED"}
        if mode == "PAINT":
            return rig_paint.begin(self, context, event)
        sel = picked(o)
        g = grip(context, o, sel, x, y)
        k = nearest(context, o, P, x, y)
        if g is not None and (k is None or g != "ANCHOR" and L[k] not in sel):
            self.kind, self.g, self.L, self.q = "BOX", g, sel, frame(context, o, sel)
        elif k is not None:
            c = L[k]
            if event.shift:
                c.select_set(not c.select_get())
                if c.select_get():
                    context.view_layer.objects.active = c
                elif sel[:-1]:
                    context.view_layer.objects.active = next(q for q in sel if q != c)
                return {"FINISHED"}
            if mode == "IK":
                self.L = limb(o, c) or [c]
                if len(self.L) < 3:
                    self.report({"INFO"}, "Un bras a besoin de deux pins avant celui-ci dans la même chaîne")
                if event.alt and len(self.L) == 3:
                    flip(context, self.L)
                    return {"FINISHED"}
                if c not in sel:
                    pick(context, [c])
                self.kind = "IK" if len(self.L) == 3 else "PINS"
                self.side = None
            else:
                if c not in sel:
                    pick(context, [c])
                self.kind, self.L = "PINS", picked(o)
        elif mode == "PIN":
            self.place(context)
        else:
            self.kind, self.keep = "RECT", sel if event.shift else []
        self.S = [np.array(c.location[:2]) * PX for c in self.L]
        return self.go(context)

    def go(self, context):
        self.S = [np.array(c.location[:2]) * PX for c in self.L]
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def place(self, context):
        o, L = self.o, rig.pins(self.o)
        rest = straighten(o, self.p) if L else self.p
        ch = max(rig_shape.chains(L), default=0) + 1 if state["new"] or not L else picked(o)[-1].get("ak_chaine", 1) if picked(o) else rig_shape.chains(L)[-1]
        state["new"] = False
        c = rig.add_pin(context, o, rest[0] / PX, rest[1] / PX, ch, key=False)
        c.location.xy = self.p / PX
        c.keyframe_insert("location", frame=context.scene.frame_current)
        pick(context, [c])
        self.kind, self.L = "NEW", [c]

    def magnet(self, context):
        if not lignes_prises.able(self.o):
            self.report({"INFO"}, "L'aimant pousse les points d'une forme ou d'un dessin")
            return {"CANCELLED"}
        wm = context.window_manager
        self.push = lignes_prises.circle(context, self.o, self.p, wm.ak_line_radius, None, wm.ak_line_smooth)
        if self.push is None:
            self.report({"INFO"}, "Aucun point du tracé dans le cercle : l'agrandir (touche ]) ou « Ajouter des points »")
            return {"CANCELLED"}
        self.kind = "MAGNET"
        return self.go(context)

    def seen(self, here):
        state["mouse"] = here

    def pull(self, context, event, x, y):
        self.drag(context, event, under(context, self.o, x, y))

    def drop(self, context):
        state["box"] = None
        self.done(context)

    def drag(self, context, event, p):
        d, k = p - self.p, self.kind
        if k in {"PINS", "NEW"}:
            if event.shift:
                d = d * (np.abs(d) == np.abs(d).max())
            for c, s in zip(self.L, self.S):
                c.location.xy = (s + d) / PX
        elif k == "IK":
            r, m, e = self.S
            m2, e2 = rm.arm(r, m, e, e + d)
            self.L[1].location.xy, self.L[2].location.xy = np.array(m2) / PX, np.array(e2) / PX
        elif k == "RECT":
            state["box"] = self.x, self.y, event.mouse_region_x, event.mouse_region_y
            L = rig.pins(self.o)
            a, b = sorted((self.x, event.mouse_region_x)), sorted((self.y, event.mouse_region_y))
            In = [c for c, q in zip(L, rig.now(self.o, L)[0]) if (lambda s: a[0] <= s.x <= a[1] and b[0] <= s.y <= b[1])(at(context, self.o, q))]
            pick(context, [*self.keep, *(c for c in In if c not in self.keep)])
            if not self.keep and not In:
                self.o.select_set(True)
                context.view_layer.objects.active = self.o
        elif k == "BOX":
            self.box(event, p, d)
        elif k == "WEIGHT":
            w = min(1, max(0, self.w[self.c] + (event.mouse_region_x - self.x) / unit(220)))
            rest = 1 - self.w[self.c]
            W = self.w * (1 - w) / rest if rest > 1e-6 else np.full(len(self.w), (1 - w) / max(len(self.w) - 1, 1))
            W[self.c] = w
            self.weigh(W)
        elif k in {"MAGNET", "PAINT"}:
            self.push.move(d)

    def box(self, event, p, d):
        x0, y0, x1, y1, a = self.q
        if self.g == "ANCHOR":
            state["anchor"] = state["anchor"][0], (a[0] + d[0], a[1] + d[1])
            return
        c = np.array(a)
        if self.g == "TURN":
            t = math.atan2(*(p - c)[::-1]) - math.atan2(*(self.p - c)[::-1])
            t = round(t / math.radians(15)) * math.radians(15) if event.shift else t
            M = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
        else:
            u, v = PARTS[self.g]
            h = np.array(handle(self.q, self.g))
            if not event.alt:                           # autour du bord opposé ; Alt : autour de l'ancre
                c = np.array([(x0 + x1) / 2 - u * (x1 - x0) / 2, (y0 + y1) / 2 - v * (y1 - y0) / 2])
            s = [(h + d - c)[i] / (h - c)[i] if (u, v)[i] and abs((h - c)[i]) > 1e-6 else 1 for i in (0, 1)]
            if event.shift and u and v:
                s = [max(s, key=abs)] * 2
            M = np.diag(s)
        for q, s in zip(self.L, self.S):
            q.location.xy = (c + M @ (s - c)) / PX

    def weigh(self, W):
        o, L = self.o, rig.pins(self.o)
        H = rig.hand(o)
        fresh = self.i not in H
        H[self.i] = {str(c[rig_shape.AT]): round(float(w), 5) for c, w in zip(L, W)}
        rig.keep_hand(o, H)
        book = o.get("ak_livre")
        if fresh or book is None:
            rig.build(o)
            return
        for k, w in enumerate(W):
            book.data.attributes[f"ak_p{k}"].data[self.i].value = w
        book.data.update()
        o.update_tag()

    def done(self, context):
        k, o = self.kind, self.o
        if k in {"PINS", "IK"} and self.moved:
            state["anchor"] = None                      # le cadre se recentre sur les pins déplacés
        if k == "NEW" and self.moved:                   # posé à côté : on ajuste sans plier
            c = self.L[0]
            c["ak_rest"] = (*(np.array(c["ak_rest"][:2]) + (np.array(c.location[:2]) - self.S[0] / PX)), 0.0)
            c.keyframe_insert("location", frame=context.scene.frame_current)
            rig.build(o)
        elif k in {"PINS", "IK"} and self.moved or k == "BOX" and self.moved and self.g != "ANCHOR":
            key(context, self.L)
        elif k == "RECT" and not self.moved:
            pick(context, self.keep or [o])
        elif k == "MAGNET" and self.moved or k == "PAINT":
            self.push.done(context)

    def undo(self, context):
        state["box"] = None
        k = self.kind
        if k == "NEW":
            rig.remove(self.o, self.L)
            pick(context, [self.o])
        elif k in {"PINS", "IK", "BOX"}:
            for c, s in zip(self.L, self.S):
                c.location.xy = s / PX
        elif k == "WEIGHT" and self.moved:
            self.weigh(self.w)
        elif k in {"MAGNET", "PAINT"}:
            self.push.restore()


class AK_OT_rig_hover(bpy.types.Operator):
    "Montre ce que fera le clic"
    bl_idname = "nemo_kit.rig_hover"
    bl_label = "Shapper : survol"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if context.region_data and context.region.type == "WINDOW":
            state["mouse"], state["cmd"] = (event.mouse_region_x, event.mouse_region_y), event.oskey or event.ctrl
            context.area.tag_redraw()
        return {"PASS_THROUGH"}


# ---------------------------------------------------------------- dessin sur la compo
def _draw():
    c = bpy.context
    try:
        if not active(c) or c.region_data is None or c.screen.is_animation_playing or c.window_manager.ak_rig_mode == "BONE":
            return
        o, u, p, m, mode = layer(c), unit, Pen(), state["mouse"], c.window_manager.ak_rig_mode
        white, dark, words = rgb("FFFFFF"), rgb("10141C"), []
        if o:
            L = rig.pins(o)
            S = lambda q: at(c, o, q)
            cmd = state["cmd"] or state["box"] is None and mode == "WEIGHT"
            seen = rig_paint.draw(c, o, picked(o)[-1]) if mode == "PAINT" and picked(o) else None
            if seen and m:
                d = np.linalg.norm(seen[0] - m, axis=1)
                if d.min() < u(20):
                    words.append((m[0] + u(16), m[1] - u(16), f"{seen[1][d.argmin()] * 100:.0f} %", white))
            if (mode == "MAGNET" or cmd) and o.type == "CURVE":
                V, _A = verts(o)
                B = rig.bent(o, V, L)[0] if len(V) else V
                W = rig.matrix(o, V, L) if L and len(V) else None
                k = next((L.index(x) for x in picked(o)[-1:]), None)
                pts = [S(b) for b in B]
                near = {i for i, q in enumerate(pts) if mode == "MAGNET" and m and (q - Vector(m)).length < (S((c.window_manager.ak_line_radius, 0)) - S((0, 0))).length}
                H = rig.hand(o)
                for i, q in enumerate(pts):
                    on = i in near or state["vert"] == (o.name, i) and cmd
                    p.box(q.x, q.y, u(3.4), u(3.4), rgb("4F8CFF") if on else white, 0, dark, u(1.2))
                    if cmd and W is not None and k is not None:
                        words.append((q.x + u(7), q.y + u(5), f"{W[i][k] * 100:.0f} %", rgb(COLORS[rig_shape.chains(L)[k] % len(COLORS)]) if i in H else white))
            if L:
                Q, spin = rig.now(o, L)
                ch, P = rig_shape.chains(L), [S(q) for q in Q]
                order = {x: n for n, x in enumerate(sorted(set(ch)))}
                for k, (a, _b) in enumerate(rm.spans(ch)):         # les os
                    if a != k:
                        A, B, col = P[a], P[k], rgb(COLORS[order[ch[k]] % len(COLORS)])
                        d = B - A
                        if d.length > 1:
                            n = Vector((-d.y, d.x)).normalized() * u(4.5)
                            e = A + d * .18
                            p.tri(A, e + n, e - n, col[:3] + (.55,))
                            p.tri(e + n, B, e - n, col[:3] + (.38,))
                            p.line([A, B], col, u(1.4))
                sel = picked(o)
                if len(sel) > 1 and mode == "MOVE" and not state["box"]:
                    q = frame(c, o, sel)
                    p.line([S(handle(q, i)) for i in range(4)], white[:3] + (.75,), u(1), closed=True)
                    for i in range(8):
                        p.box(*S(handle(q, i)), u(3), u(3), white, 0, dark, u(1))
                    a = S(q[4])
                    p.line(arc(a.x, a.y, u(5), 0, 360, 20), white, u(1.2))
                    p.line([a - Vector((u(8), 0)), a + Vector((u(8), 0))], white, u(1))
                    p.line([a - Vector((0, u(8))), a + Vector((0, u(8)))], white, u(1))
                hot = nearest(c, o, Q, *m) if m and mode != "MAGNET" else None
                for k, (x, q) in enumerate(zip(L, P)):
                    on, col = x in sel, rgb(COLORS[order[ch[k]] % len(COLORS)])
                    p.dot(q.x, q.y, u(7.5 if on or k == hot else 6), white if on else col, col if on else white, u(2 if on else 1.6))
                if len(L) > 1 and sel and not cmd:
                    x = P[L.index(sel[-1])]
                    words.append((x.x + u(12), x.y + u(8), str(sel[-1][rig_shape.AT]), white))
        if mode in {"MAGNET", "PAINT"} and m and o:
            r = (at(c, o, (c.window_manager.ak_line_radius, 0)) - at(c, o, (0, 0))).length
            p.line(arc(*m, r, 0, 360, 48), dark[:3] + (.5,), u(2.6))
            p.line(arc(*m, r, 0, 360, 48), white, u(1.2))
        if state["box"]:
            x0, y0, x1, y1 = state["box"]
            p.rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), rgb("4F8CFF")[:3] + (.14,))
            p.line([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], rgb("4F8CFF"), u(1), closed=True)
        for x, y, s, _c in words:
            p.rect(x - u(3), y - u(4), x + width(s, u(11)) + u(3), y + u(11), dark[:3] + (.78,), u(3))
        p.flush()
        for x, y, s, col in words:
            text(x, y, s, u(11), col)
    except ReferenceError:
        pass


ev = lambda t, v="PRESS", **m: {"type": t, "value": v, **m}
_do = lambda t, k, value=0.0, **m: ("nemo_kit.rig_do", ev(t, **m), {"properties": [("do", k), ("value", value)]})
AK_T_shapper = type("AK_T_shapper", (bpy.types.WorkSpaceTool,), {
    "bl_space_type": "VIEW_3D", "bl_context_mode": "OBJECT", "bl_idname": "ak.shapper", "bl_label": "Shapper", "bl_description": "Plier un calque avec des pins", "bl_icon": "ops.generic.select", "bl_cursor": "DEFAULT", "bl_widget": None,
    "bl_keymap": (("nemo_kit.rig_tool", ev("LEFTMOUSE", any=True), None), ("nemo_kit.maille_os", ev("LEFTMOUSE", any=True), None),      # Blender les lit à l'envers : les os d'abord
                  ("nemo_kit.rig_hover", ev("MOUSEMOVE", "ANY", any=True), None),
                  *(("nemo_kit.rig_hover", ev(k, "ANY", any=True), None) for k in ("OSKEY", "LEFT_CTRL", "RIGHT_CTRL")),
                  _do("BACK_SPACE", "DROP"), _do("DEL", "DROP"), _do("RET", "CHAIN"), _do("LEFT_BRACKET", "RADIUS", .87), _do("RIGHT_BRACKET", "RADIUS", 1.15),
                  ("nemo_kit.tool", ev("ESC"), {"properties": [("tool", "SELECT")]}))})
classes = (AK_OT_rig_tool, AK_OT_rig_hover)


def _fresh(_wm, context):
    """Le geste choisi dans le volet se voit tout de suite dans la compo : la carte des influences"""
    for a in reperes.partout(context):
        a.tag_redraw()


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    W = bpy.types.WindowManager
    W.ak_rig_mode = EnumProperty(name="Geste", items=MODES, update=_fresh)
    W.ak_rig_force = FloatProperty(name="Force", description="Ce qu'un passage du pinceau ajoute ou retire", default=.5, min=.02, max=1, subtype="FACTOR")
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    W = bpy.types.WindowManager
    del W.ak_rig_mode, W.ak_rig_force
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
