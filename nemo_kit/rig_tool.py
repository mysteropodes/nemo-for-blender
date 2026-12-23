"""Shapper à la souris : poser des pins, les bouger, plier un bras à deux os, pousser les points du tracé, régler les influences. Et le volet qui va avec."""
import json
import math
import bpy
import numpy as np
from bpy.props import EnumProperty, FloatProperty, StringProperty
from mathutils import Vector
from . import pen, reshape, rig, rig_math as rm, rig_paint, rig_shape
from .cage import PARTS
from .comp import PX
from .gfx import Pen, arc, text, width
from .style import rgb
from .tirer import Pull
from .units import T, in_comp

MODES = (("PIN", "Poser", "Cliquer pour poser les pins l'un après l'autre, du haut du membre vers son bout"), ("MOVE", "Bouger", "Tirer un pin ou plusieurs. Maj pour en ajouter, tirer dans le vide pour encadrer"),
         ("IK", "Bras", "Tirer la main : l'épaule reste en place et le coude se plie. Alt+clic : plier dans l'autre sens"), ("MAGNET", "Aimant", "Pousser les points du tracé pris dans le cercle"),
         ("PAINT", "Peindre", "Cliquer sur un pin, puis peindre son influence. Alt : retirer. Maj : adoucir. Touches [ et ] : taille du pinceau"))
COLORS = ("4F8CFF", "FF9F45", "3DDC97", "FF5D8F", "B78CFF", "FFD84D")
state = {"mouse": None, "cmd": False, "vert": None, "anchor": None, "box": None, "new": False}
_handle = None
unit = lambda v=1: T().px(v) if T() else v


# ---------------------------------------------------------------- ce qu'on tient
def layer(context):
    o = context.object
    return rig.of(o) if o and o.select_get() and not o.hide_select else None


def picked(o):
    return [c for c in rig.pins(o) if c.select_get()] if o else []


def pick(context, L, extend=False):
    if not extend:
        for x in context.selected_objects:
            x.select_set(False)
    for c in L:
        c.select_set(True)
    if L:
        context.view_layer.objects.active = L[-1]


def key(context, L):
    for c in L if T() else ():
        T().key_if_animated(context, c, "location", None)
    if L and L[0].parent:
        rig.dirty.add(L[0].parent.name)


def active(context):
    if context.mode != "OBJECT" or not in_comp(context.scene):
        return False
    t = context.workspace.tools.from_space_view3d_mode("OBJECT")
    return t is not None and t.idname == "ak.shapper"


def at(context, o, p):
    """Un point du calque, en pixels de calque → pixels d'écran"""
    return pen.screen(context.region, context.region_data, o, Vector((p[0] / PX, p[1] / PX, 0)))


def under(context, o, x, y):
    v = pen.local(context, o, x, y)
    return np.array([v.x * PX, v.y * PX])


def verts(o):
    """Points du tracé au repos, en pixels, avec leur adresse"""
    if o.type != "CURVE":
        return np.zeros((0, 2)), []
    A = [(s, i) for s, sp in enumerate(o.data.splines) for i in range(len(sp.bezier_points))]
    return np.array([o.data.splines[s].bezier_points[i].co[:2] for s, i in A], float).reshape(-1, 2) * PX, A


def nearest(context, o, P, x, y, r=11):
    d = [(at(context, o, p) - Vector((x, y))).length for p in P]
    k = min(range(len(d)), key=d.__getitem__, default=None)
    return k if k is not None and d[k] < unit(r) else None


# ---------------------------------------------------------------- le cadre de plusieurs pins
def frame(context, o, L):
    """(x0, y0, x1, y1, ancre) du cadre, en pixels de calque"""
    P = np.array([[c.location.x, c.location.y] for c in L]) * PX
    a, b = P.min(0), P.max(0)
    one = (at(context, o, (1, 0)) - at(context, o, (0, 0))).length or 1
    m = unit(16) / one
    a, b, k = a - m, b + m, tuple(c.name for c in L)
    if not state["anchor"] or state["anchor"][0] != k:
        state["anchor"] = k, tuple((a + b) / 2)
    return *a, *b, state["anchor"][1]


def handle(q, i):
    u, v = PARTS[i]
    return (q[0] + q[2]) / 2 + u * (q[2] - q[0]) / 2, (q[1] + q[3]) / 2 + v * (q[3] - q[1]) / 2


def grip(context, o, L, x, y):
    """Poignée du cadre sous la souris : 0-7, « TURN », « ANCHOR » ou None"""
    if len(L) < 2 or context.window_manager.ak_rig_mode != "MOVE":
        return None
    q, m = frame(context, o, L), Vector((x, y))
    if (at(context, o, q[4]) - m).length < unit(9):
        return "ANCHOR"
    d = [(at(context, o, handle(q, i)) - m).length for i in range(8)]
    k = min(range(8), key=d.__getitem__)
    if d[k] < unit(8):
        return k
    if min(d[:4]) < unit(26):
        v = under(context, o, x, y)
        if not (q[0] <= v[0] <= q[2] and q[1] <= v[1] <= q[3]):
            return "TURN"
    return None


# ---------------------------------------------------------------- bras
def limb(o, c):
    """Les trois pins du bras : ceux qui sont choisis dans la même chaîne, ou ce pin et les deux d'avant"""
    ch = c.get("ak_chaine", 1)
    L = [x for x in picked(o) if x.get("ak_chaine", 1) == ch]
    if len(L) == 3 and c in L:
        return L if c == L[2] else L[::-1] if c == L[0] else None
    L = [x for x in rig.pins(o) if x.get("ak_chaine", 1) == ch]
    i = L.index(c)
    return L[i - 2:i + 1] if i > 1 else None


def flip(context, L):
    r, m, e = (np.array(c.location[:2]) for c in L)
    d = e - r
    q = r + d * ((m - r) @ d) / max(d @ d, 1e-9)
    L[1].location.xy = 2 * q - m
    key(context, L)


# ---------------------------------------------------------------- pose de repos retrouvée sous un point déjà plié
def straighten(o, p):
    q = np.array(p, float)
    for _ in range(40):
        B, a, b = rig.bent(o, [q])
        d = p - B[0]
        if abs(d).max() < 1e-3:
            break
        n = max(a[0] ** 2 + b[0] ** 2, .05)
        q = q + np.array([a[0] * d[0] + b[0] * d[1], a[0] * d[1] - b[0] * d[0]]) / n * .8
    return q


class AK_OT_rig_tool(Pull, bpy.types.Operator):
    "Shapper : poser et bouger les pins"
    bl_idname = "nemo_kit.rig_tool"
    bl_label = "Shapper"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        from .mouse import comp_view
        from . import tools
        if not comp_view(context) or context.mode != "OBJECT":
            return {"PASS_THROUGH"}
        x, y, mode = event.mouse_region_x, event.mouse_region_y, context.window_manager.ak_rig_mode
        self.x, self.y, self.moved, self.kind, self.L = x, y, False, None, []
        self.o = o = layer(context)
        cmd = event.oskey or event.ctrl
        if o is None:
            u = tools.under(context, tools.on_plane(context, x, y), rig.KINDS)
            if u is None or not rig.able(u):
                self.report({"INFO"}, "Cliquer sur une forme, un texte, une image ou un dessin")
                return {"CANCELLED"}
            tools.focus(context, u)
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
        ch = max(rig.chains(L), default=0) + 1 if state["new"] or not L else picked(o)[-1].get("ak_chaine", 1) if picked(o) else rig.chains(L)[-1]
        state["new"] = False
        c = rig.add_pin(context, o, rest[0] / PX, rest[1] / PX, ch, key=False)
        c.location.xy = self.p / PX
        c.keyframe_insert("location", frame=context.scene.frame_current)
        pick(context, [c])
        self.kind, self.L = "NEW", [c]

    def magnet(self, context):
        if not reshape.able(self.o):
            self.report({"INFO"}, "L'aimant pousse les points d'une forme ou d'un dessin")
            return {"CANCELLED"}
        wm = context.window_manager
        self.push = reshape.circle(context, self.o, self.p, wm.ak_line_radius, None, wm.ak_line_smooth)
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
        H[self.i] = {str(c[rig.AT]): round(float(w), 5) for c, w in zip(L, W)}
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


# ---------------------------------------------------------------- les boutons
def subdivide(o):
    """Un point au milieu de chaque segment, dans toutes les poses du tracé"""
    from . import trace
    cu, H = o.data, rig.hand(o)
    P, back = pen.read(cu), {}

    def denser(paths):
        for q in paths:
            for a, _b in reversed(pen.segments(q)):
                pen.insert(q, a, .5)
        return paths
    n = m = 0                                           # les influences réglées à la main suivent leurs points
    for q in P:
        size, old = len(q["pts"]), n
        for i in range(size):
            back[m] = old + i
            m += 2 if i < size - 1 or q["closed"] else 1
        n += size
    ps = trace.poses(o)
    v = lambda x, y: Vector((x, y, 0))
    for k, sh in ps.items():
        Q = denser([{"closed": s[0], "pts": [[v(*p[1:3]), v(*p[3:5]), v(*p[5:7]), bool(p[0])] for p in s[1:]]} for s in sh])
        ps[k] = [[q["closed"], *([int(p[3]), *(round(c, 5) for h in p[:3] for c in h[:2])] for p in q["pts"])] for q in Q]
    pen.write(cu, denser(P))
    if ps:
        o["ak_poses"] = json.dumps(ps)
    if H:
        rig.keep_hand(o, {new: H[old] for new, old in back.items() if old in H})
    if rig.pins(o):
        rig.build(o)


class AK_OT_rig_do(bpy.types.Operator):
    "Shapper"
    bl_idname = "nemo_kit.rig_do"
    bl_label = "Shapper"
    bl_options = {"REGISTER", "UNDO"}
    do: StringProperty()
    value: FloatProperty()
    TIPS = {"CHAIN": "Le prochain pin posé commence un autre membre", "REST": "Remettre les pins choisis, ou tous, à leur place de départ, avec une clé", "DROP": "Supprimer les pins choisis",
            "CLEAR": "Enlever tous les pins et la déformation", "NULL": "Un nul suit chaque pin choisi, ou le point du tracé choisi par Cmd+clic, avec sa rotation. On y attache un autre calque",
            "NULLPOS": "Pareil, sans la rotation", "SUBDIVIDE": "Un point de plus au milieu de chaque segment du tracé, pour l'aimant et les influences", "CORNERS": "Déformer en perspective par ses quatre coins",
            "FLIP": "Plier le coude dans l'autre sens", "AUTO": "Oublier les influences peintes et réglées à la main", "KEYS": "Poser une clé sur tous les pins", "ALL": "Choisir tous les pins", "OPEN": "Ouvrir le volet Shapper"}

    @classmethod
    def description(cls, context, p):
        return cls.TIPS.get(p.do, "")

    def execute(self, context):
        k, o, wm = self.do, layer(context), context.window_manager
        if k == "OPEN":
            from . import panes
            panes.show(context, "Shapper", "R")
            return {"FINISHED"}
        if k == "RADIUS":
            wm.ak_line_radius *= self.value
            return {"FINISHED"}
        if o is None:
            self.report({"WARNING"}, "Choisir d'abord une forme, un texte, une image ou un dessin")
            return {"CANCELLED"}
        L, sel = rig.pins(o), picked(o)
        if k == "CHAIN":
            state["new"], wm.ak_rig_mode = True, "PIN"
        elif k == "REST":
            for c in sel or L:
                c.location, c.rotation_euler = c["ak_rest"], (0, 0, 0)
            key(context, sel or L)
        elif k == "KEYS":
            for c in L:
                c.keyframe_insert("location", frame=context.scene.frame_current)
        elif k == "ALL":
            pick(context, L)
        elif k in {"DROP", "CLEAR"}:
            if k == "DROP" and not sel:
                return {"PASS_THROUGH"}
            rig.remove(o, sel if k == "DROP" else L)
            pick(context, [o])
        elif k in {"NULL", "NULLPOS"}:
            return self.nulls(context, o, sel, k == "NULL")
        elif k == "SUBDIVIDE" and o.type == "CURVE":
            subdivide(o)
        elif k == "CORNERS":
            from . import fx
            fx.add(context, o, "pin")
            fx.rebuild(o)
        elif k == "FLIP":
            A = limb(o, sel[-1]) if sel else None
            if A is None:
                self.report({"INFO"}, "Choisir le bout d'un bras de trois pins")
                return {"CANCELLED"}
            flip(context, A)
        elif k == "AUTO":
            rig.keep_hand(o, {})
            rig_shape.plain(o)
            rig.build(o)
        if T():
            T().redraw()
        return {"FINISHED"}

    def nulls(self, context, o, sel, turn):
        if not rig.pins(o):
            self.report({"INFO"}, "Poser d'abord des pins")
            return {"CANCELLED"}
        V, _A = verts(o)
        i = state["vert"][1] if state["vert"] and state["vert"][0] == o.name and state["vert"][1] < len(V) else None
        if i is not None:
            rig.add_null(context, o, *(V[i] / PX), vert=i, turn=turn, name=f"Suit le point {i + 1} – {o.name}")
        elif sel:
            for c in sel:
                rig.add_null(context, o, *c["ak_rest"][:2], turn=turn, name=f"Suit {c.name}")
        else:
            self.report({"INFO"}, "Choisir un pin, ou Cmd+clic sur un point du tracé")
            return {"CANCELLED"}
        return {"FINISHED"}


# ---------------------------------------------------------------- le volet
class AK_PT_rig(bpy.types.Panel):
    bl_label = "Shapper"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Shapper"

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context) and in_comp(context.scene)

    def draw_header_preset(self, context):
        from . import floating
        floating.button(self.layout, context, "R")

    def draw(self, context):
        lay, wm, o = self.layout, context.window_manager, layer(context)
        do = lambda l, k, t, i="NONE": setattr(l.operator("nemo_kit.rig_do", text=t, icon=i), "do", k)
        c = lay.column(align=True)
        if active(context):
            r = c.row(align=True)
            for i, (k, *_x) in enumerate(MODES):
                r = c.row(align=True) if i == 3 else r
                r.prop_enum(wm, "ak_rig_mode", k)
        else:
            c.operator("nemo_kit.tool", text="Prendre l'outil Shapper", icon="GROUP_BONE").tool = "SHAPPER"
        if o is None:
            c = lay.column()
            c.enabled = False
            c.label(text="Choisir une forme, un texte, une image")
            c.label(text="ou un dessin")
            return
        q, L, sel = o.ak_rig, rig.pins(o), picked(o)
        if wm.ak_rig_mode == "MAGNET" and active(context):
            c = lay.column(align=True)
            c.prop(wm, "ak_line_radius")
            if o.type == "CURVE":
                c.prop(wm, "ak_line_smooth")
        if wm.ak_rig_mode == "PAINT" and active(context) and L:
            c = lay.column(align=True)
            c.prop(wm, "ak_line_radius")
            c.prop(wm, "ak_rig_force", slider=True)
            c.label(text=f"Influence de {sel[-1].name.split(' – ')[0]}" if sel else "Cliquer sur un pin")
        c = lay.column(align=True)
        c.label(text=f"{o.name}   {len(L)} pin{'s' if len(L) > 1 else ''}" + (f", {len(set(rig.chains(L)))} chaînes" if len(set(rig.chains(L))) > 1 else ""))
        r = c.row(align=True)
        do(r, "CHAIN", "Nouvelle chaîne", "ADD")
        if L:
            do(r, "ALL", "Tout choisir")
            r = c.row(align=True)
            do(r, "REST", "Pose de repos")
            do(r, "KEYS", "Clé partout")
            if sel:
                r = c.row(align=True)
                do(r, "DROP", "Supprimer le pin" if len(sel) == 1 else f"Supprimer {len(sel)} pins")
                do(r, "FLIP", "Plier à l'envers")
                r = lay.row(align=True)
                r.prop(sel[-1], "rotation_euler", index=2, text="Torsion")
                r.prop(sel[-1], "ak_masse")
            lay.separator()
            c = lay.column(align=True)
            c.label(text="Déformation")
            c.prop(q, "listed")
            c.prop(q, "zone")
            c.prop(q, "stiff", slider=True)
            if rig_shape.cage(o):
                c.prop(q, "vol", slider=True)
            if o.type == "CURVE":
                c.prop(q, "cuts", slider=True)
            if rig.hand(o) or rig_shape.painted(o):
                do(c, "AUTO", "Influences automatiques")
        if o.type == "CURVE":
            r = c.row(align=True)
            do(r, "SUBDIVIDE", "Ajouter des points")
            do(r, "CORNERS", "Quatre coins")
        if not L:
            return
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Accrocher un nul")
        r = c.row(align=True)
        do(r, "NULL", "Avec la rotation", "EMPTY_AXIS")
        do(r, "NULLPOS", "Position seule")
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Ressort")
        c.prop(q, "amount", slider=True)
        c = c.column(align=True)
        c.enabled = q.amount > 0
        for n in ("freq", "damp", "inertia", "gravity"):
            c.prop(q, n, slider=True)
        c.prop(q, "follow")
        c.separator()
        c.label(text="Vent")
        c.prop(q, "wind", slider=True)
        c = c.column(align=True)
        c.enabled = q.amount > 0 and q.wind != 0
        c.prop(q, "mode", text="")
        for n in ("wfreq", "woff", "wdir"):
            c.prop(q, n, slider=True)


# ---------------------------------------------------------------- dessin sur la compo
def _draw():
    c = bpy.context
    try:
        if not active(c) or c.region_data is None or c.screen.is_animation_playing:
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
                        words.append((q.x + u(7), q.y + u(5), f"{W[i][k] * 100:.0f} %", rgb(COLORS[rig.chains(L)[k] % len(COLORS)]) if i in H else white))
            if L:
                Q, spin = rig.now(o, L)
                ch, P = rig.chains(L), [S(q) for q in Q]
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
                    words.append((x.x + u(12), x.y + u(8), str(sel[-1][rig.AT]), white))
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
    "bl_keymap": (("nemo_kit.rig_tool", ev("LEFTMOUSE", any=True), None), ("nemo_kit.rig_hover", ev("MOUSEMOVE", "ANY", any=True), None),
                  *(("nemo_kit.rig_hover", ev(k, "ANY", any=True), None) for k in ("OSKEY", "LEFT_CTRL", "RIGHT_CTRL")),
                  _do("BACK_SPACE", "DROP"), _do("DEL", "DROP"), _do("RET", "CHAIN"), _do("LEFT_BRACKET", "RADIUS", .87), _do("RIGHT_BRACKET", "RADIUS", 1.15),
                  ("nemo_kit.tool", ev("ESC"), {"properties": [("tool", "SELECT")]}))})
classes = (AK_OT_rig_tool, AK_OT_rig_hover, AK_OT_rig_do, AK_PT_rig)


def _fresh(_wm, context):
    """Le geste choisi dans le volet se voit tout de suite dans la compo : la carte des influences"""
    for a in context.screen.areas if context.screen else ():
        a.tag_redraw()


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    W = bpy.types.WindowManager
    W.ak_rig_mode = EnumProperty(name="Geste", items=MODES, update=_fresh)
    W.ak_rig_force = FloatProperty(name="Force", description="Ce qu'un passage du pinceau ajoute ou retire", default=.5, min=.02, max=1, subtype="FACTOR")
    if not bpy.app.background:
        bpy.utils.register_tool(AK_T_shapper)
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
        bpy.utils.unregister_tool(AK_T_shapper)
    W = bpy.types.WindowManager
    del W.ak_rig_mode, W.ak_rig_force
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
