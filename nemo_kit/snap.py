"""Aligner (Snapping), comme dans After : déplacer un calque, tirer une poignée ou l'ancrage accroche aux autres calques, à la compo, aux marges et aux repères.
L'aimant, en haut à droite de la compo, l'allume ; Cmd, ou Ctrl, tenu pendant le geste l'inverse. Les cibles se mesurent une seule fois, au début du geste."""
import bpy
import numpy as np
from bpy.props import IntProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d
from mathutils import Matrix, Vector
from . import anchor, anchor_vue, ancre, cadres, cage, canvas, parents_lus, pivot_place, reperes, rulers
from .comp import frame
from .gfx import Pen
from .reperes import T
from .rulers import rgb

NEAR = 8                                                # portée, en pixels d'écran
live = []                                               # traits à montrer : (x0, y0, x1, y1)
mark = []                                               # place de l'ancrage pendant qu'on le tire
_handle = None


def prefs():
    a = bpy.context.preferences.addons.get(__package__)
    return a.preferences if a else None


def wanted(event):
    p = prefs()
    return bool(p and p.snapping) != bool(event.oskey or event.ctrl)


def ui(v):
    return T().px(v) if T() else v


# ---------------------------------------------------------------- cibles
def _screen(context, m, P):
    """Points d'un calque → pixels de la vue, à plat : l'aimant suit les axes de la compo, même vue tournée"""
    q = np.asarray(context.region_data.perspective_matrix @ m, float) @ np.array([(*p, 1.0) for p in P]).T
    w = np.where(np.abs(q[3]) < 1e-9, 1e-9, q[3])
    return canvas.of(context).flat((q[0] / w + 1) / 2 * context.region.width, (q[1] / w + 1) / 2 * context.region.height)


def _flat(context, p):
    return Vector(canvas.of(context).flat(*p)) if p is not None else None


def corners(o):
    """Les quatre coins du calque avant ses effets"""
    if o.type in {"EMPTY", "LIGHT", "SPEAKER", "CAMERA"} and "ak_ctl" not in o:
        return [Vector()]
    x, y = pivot_place._bare(o)
    return [Vector((a, b, 0)) for a in (min(x), max(x)) for b in (min(y), max(y))]


def _family(o, L):
    """Lui-même, ou un parent qui l'emmène"""
    return any(q in L for q in parents_lus.line(o, True))


def targets(context, movers, own=False):
    """([(x, de, à)], [(y, de, à)]) : bords, milieux et ancrages des autres calques visibles, compo, marges, repères. own : le calque lui-même en fait partie"""
    X, Y, s = [], [], context.scene
    movers = set(movers)
    held = {p for o in movers for p in _up(o)}          # un dossier s'agrandit avec ce qu'on y déplace : pas une cible
    listed = [o for o in (T().layers(context) if T() else s.objects) if o.visible_get() and o.type not in {"CAMERA", "LIGHT", "SPEAKER"}]
    for o in listed:
        if "ak_adjust" in o or o in held or not own and _family(o, movers) or own and o not in movers and _family(o, movers) and any("ak_ctl" in m for m in movers):
            continue
        x, y = _screen(context, o.matrix_world, [*corners(o), *([] if own and o in movers else [ancre.point(o)])])
        b, c = (x[:-1], y[:-1]) if len(x) > 4 else (x, y)
        x0, x1, y0, y1 = b.min(), b.max(), c.min(), c.max()
        X += [(v, y0, y1) for v in (x0, (x0 + x1) / 2, x1)]
        Y += [(v, x0, x1) for v in (y0, (y0 + y1) / 2, y1)]
        if len(x) > 4:
            X.append((x[-1], y[-1], y[-1]))
            Y.append((y[-1], x[-1], x[-1]))
    f = frame(context)
    if f:
        x0, y0, x1, y1 = f
        A = [(0, 0)]
        cam = s.camera.data if s.camera else None
        if cam and cam.show_safe_areas:                 # les marges que la vue dessine
            A += [tuple(s.safe_areas.title), tuple(s.safe_areas.action)]
        for a, b in A:
            dx, dy = (x1 - x0) * a / 2, (y1 - y0) * b / 2
            X += [(v, y0, y1) for v in (x0 + dx, x1 - dx)]
            Y += [(v, x0, x1) for v in (y0 + dy, y1 - dy)]
        X.append(((x0 + x1) / 2, y0, y1))
        Y.append(((y0 + y1) / 2, x0, x1))
        if s.ak_show_guides and rulers.ready(context):
            g = context.region
            for a, v in rulers.guides(s):
                q = rulers.to_screen(context, f, a, v)
                X.append((q, 0, g.height)) if a == "x" else Y.append((q, 0, g.width))
    return np.array(X, float).reshape(-1, 3), np.array(Y, float).reshape(-1, 3)


def _up(o):
    yield from parents_lus.line(o)[1:]


def find(V, t, gain=1.0):
    """Le plus petit écart entre mes places V et les cibles, ou None. gain : pixels de souris par pixel d'écart"""
    if not len(V) or not len(t):
        return None
    d = t[:, 0][None, :] - np.asarray(V, float)[:, None]
    k = d.ravel()[np.abs(d).argmin()]
    return float(k) if abs(k) * gain <= ui(NEAR) else None


def lines(VX, VY, t, box):
    """Les traits des cibles touchées, une fois le calque à sa place"""
    x0, y0, x1, y1 = box
    out = []
    for V, L, lo, hi, tall in ((VX, t[0], y0, y1, True), (VY, t[1], x0, x1, False)):
        if V is None or not len(L):
            continue
        for v in V:
            q = L[np.abs(L[:, 0] - v) < .6]
            if len(q):
                a, b = min(lo, q[:, 1].min()), max(hi, q[:, 2].max())
                w = float(q[0, 0])
                out.append((w, a, w, b) if tall else (a, w, b, w))
    return out


# ---------------------------------------------------------------- gestes
def tops(L):
    """Un enfant dont le parent bouge déjà le suit"""
    return [o for o in L if not any(q in L for q in parents_lus.line(o, True)[1:])]


def _lin(o):
    """De la Position du calque au monde, parents et tracés suivis compris"""
    b = o.matrix_basis.to_3x3()
    if abs(b.determinant()) > 1e-12 and abs(o.matrix_world.to_3x3().determinant()) > 1e-12:
        return o.matrix_world.to_3x3() @ b.inverted()
    return (o.parent.matrix_world @ o.matrix_parent_inverse).to_3x3() if o.parent else Matrix.Identity(3)


class _Drag:
    bl_options = {"UNDO", "INTERNAL"}
    grip = True

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.region_data is not None

    def begin(self, context, event, at):
        g = context.region
        # une poignée ne part qu'une fois la souris en route : on compte depuis le clic
        self.turn = canvas.of(context)
        self.m = Vector(self.turn.flat(event.mouse_region_x, event.mouse_region_y))
        self.m0 = Vector(self.turn.flat(event.mouse_prev_press_x - g.x, event.mouse_prev_press_y - g.y)) if self.grip else self.m.copy()
        self.at, self.moved, self.t = at.copy(), False, None
        self.p0 = _flat(context, location_3d_to_region_2d(g, context.region_data, at)) or self.m0.copy()
        context.window_manager.modal_handler_add(self)
        self.step(context, event)
        return {"RUNNING_MODAL"}

    def world(self, context, d):
        """Déplacement dans la compo pour d pixels d'écran"""
        g, r = context.region, context.region_data
        return region_2d_to_location_3d(g, r, self.turn.screen(*(self.p0 + d)), self.at) - region_2d_to_location_3d(g, r, self.turn.screen(*self.p0), self.at)

    def modal(self, context, event):
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self.back(context)
            return self.end(context, {"CANCELLED"})
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            if self.moved:
                self.done(context)
                return self.end(context, {"FINISHED"})
            return self.end(context, {"CANCELLED"})
        if event.type == "MOUSEMOVE":
            self.m = Vector(self.turn.flat(event.mouse_region_x, event.mouse_region_y))
        if event.type in {"MOUSEMOVE", "OSKEY", "LEFT_CTRL", "RIGHT_CTRL", "LEFT_SHIFT", "RIGHT_SHIFT"}:
            self.step(context, event)
        return {"RUNNING_MODAL"}

    def step(self, context, event):
        d = self.m - self.m0
        if not self.moved and d.length < 1:
            return
        self.moved, live[:] = True, []
        on = wanted(event)
        if on and self.t is None:
            self.t = self.aims(context)
        self.go(context, d, on, event.shift)
        context.area.tag_redraw()

    def slide(self, d, on, shift, VX, VY):
        """Glissement libre, ou sur un seul axe avec Maj"""
        fx, fy = not shift or abs(d.x) >= abs(d.y), not shift or abs(d.x) < abs(d.y)
        d = Vector((d.x if fx else 0, d.y if fy else 0))
        if on:
            a, b = find(VX + d.x, self.t[0]) if fx else None, find(VY + d.y, self.t[1]) if fy else None
            d += Vector((a or 0, b or 0))
            x, y = VX + d.x, VY + d.y
            live[:] = lines(x if a is not None else None, y if b is not None else None, self.t, (x.min(), y.min(), x.max(), y.max()))
        return d

    def end(self, context, r):
        live.clear()
        mark.clear()
        context.area.tag_redraw()
        return r


class AK_OT_move(_Drag, bpy.types.Operator):
    "Déplacer les calques choisis. Maj : un seul axe. Cmd : inverse l'aimantation"
    bl_idname = "nemo_kit.move"
    bl_label = "Déplacer"

    def invoke(self, context, event):
        L = tops([o for o in context.selected_objects if not o.hide_select])
        if not L:
            return {"CANCELLED"}
        self.L = [(o.name, o.location.copy(), _lin(o).inverted_safe()) for o in L]
        P = [_screen(context, o.matrix_world, corners(o)) for o in L]
        x, y = (np.concatenate([p[i] for p in P]) for i in (0, 1))
        self.X, self.Y = (np.array([v.min(), (v.min() + v.max()) / 2, v.max()]) for v in (x, y))
        act = context.object if context.object in L else L[0]
        a = _screen(context, act.matrix_world, [ancre.point(act)])
        if len(L) == 1:
            self.X, self.Y = np.append(self.X, a[0]), np.append(self.Y, a[1])
        return self.begin(context, event, ancre.world(act))

    def aims(self, context):
        return targets(context, [bpy.data.objects[n] for n, *_q in self.L])

    def go(self, context, d, on, shift):
        w = self.world(context, self.slide(d, on, shift, self.X, self.Y))
        for n, p, k in self.L:
            bpy.data.objects[n].location = p + k @ w

    def back(self, context):
        for n, p, _k in self.L:
            bpy.data.objects[n].location = p

    def done(self, context):
        for n, *_q in self.L:
            if T():
                T().key_if_animated(context, bpy.data.objects[n], "location", None)


class AK_OT_grow(_Drag, bpy.types.Operator):
    "Redimensionner par cette poignée : le côté d'en face ne bouge pas. Maj : proportions. Cmd : inverse l'aimantation"
    bl_idname = "nemo_kit.grow"
    bl_label = "Redimensionner"
    part: IntProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        S, mine = [o for o in context.selected_objects if not o.hide_select], cage.ours(context)
        L = mine or cage.others(context)
        if not L:
            return {"CANCELLED"}
        at, (u, v) = cage.rect(L, cadres.box if mine else cage.plain), cage.PARTS[self.part]
        self.u, self.v, h, c = u, v, at(u, v), at(-u, -v)
        self.one = len(L) == 1
        self.inv = L[0].matrix_world.inverted_safe() if self.one else Matrix.Identity(4)
        self.h, self.c = self.inv @ h, self.inv @ c     # dans le repère du cadre
        self.L = []
        for o in L if self.one else tops(S):
            self.L.append((o.name, o.location.copy(), o.scale.copy(), o.matrix_basis.to_3x3(), o.matrix_world.copy(), _lin(o).inverted_safe(), ancre.point(o)))
        r = self.begin(context, event, h)
        q = _flat(context, location_3d_to_region_2d(context.region, context.region_data, c))
        self.way = (self.p0 - q).normalized() if q and (self.p0 - q).length > 1e-3 else Vector((1, 0))
        return r

    def aims(self, context):
        return targets(context, [bpy.data.objects[n] for n, *_q in self.L])

    def go(self, context, d, on, shift):
        x, y = self.p0 + d
        if self.u and self.v and not shift:
            e = self.slide(d, on, False, np.array([self.p0.x]), np.array([self.p0.y]))
        else:                                           # la poignée glisse sur une droite
            w = getattr(self, "way", None) or Vector((1, 0))
            k, hit = d.dot(w), []
            if on:
                x, y = self.p0 + w * k
                for i, a in enumerate((x, y)):
                    if abs(w[i]) > .05:
                        j = find([a], self.t[i], 1 / abs(w[i]))
                        if j is not None:
                            hit.append((abs(j / w[i]), j / w[i], i))
            if hit:
                _d, j, i = min(hit)
                k += j
                x, y = self.p0 + w * k
                live[:] = lines([x] if i == 0 else None, [y] if i else None, self.t, (x, y, x, y))
            e = w * k
        q = self.inv @ (self.at + self.world(context, e))
        r = self.h - self.c
        if shift:
            k = (q - self.c).dot(r) / max(r.length_squared, 1e-12)
            K = [k, k, k]
        else:
            K = [(q[i] - self.c[i]) / r[i] if (self.u, self.v)[i] and abs(r[i]) > 1e-9 else 1.0 for i in (0, 1)] + [1.0]
        self.apply([k if abs(k) > 1e-4 else 1e-4 for k in K])

    def apply(self, K):
        for n, loc, sc, b, m, inv, a in self.L:
            o = bpy.data.objects[n]
            if self.one:
                f = K
                o.scale = [s * k for s, k in zip(sc, f)]
                D = Matrix.Diagonal(f)
                o.location = loc + (b - b @ D) @ (self.c - a)
            else:                                       # plusieurs calques : autour du coin d'en face, dans les axes de la compo
                D, m3 = Matrix.Diagonal(K), m.to_3x3()
                f = [(D @ m3.col[i]).length / max(m3.col[i].length, 1e-9) for i in range(3)]
                o.scale = [s * k for s, k in zip(sc, f)]
                p = m @ a
                o.location = loc + inv @ (self.c + D @ (p - self.c) - p)

    def back(self, context):
        for n, loc, sc, *_q in self.L:
            o = bpy.data.objects[n]
            o.location, o.scale = loc, sc

    def done(self, context):
        for n, *_q in self.L:
            for p in ("scale", "location") if T() else ():
                T().key_if_animated(context, bpy.data.objects[n], p, None)


class AK_OT_anchor_drag(_Drag, bpy.types.Operator):
    "Tirer le point d'ancrage. Le calque ne bouge pas : sa position compense. Maj : un seul axe. Cmd : inverse l'aimantation"
    bl_idname = "nemo_kit.anchor_drag"
    bl_label = "Déplacer le point d'ancrage"
    grip = False

    def invoke(self, context, event):
        from .reperes import comp_view
        from .tools import under
        from .vue_prise import on_plane
        from .outil_actif import focus
        if not comp_view(context):
            return {"PASS_THROUGH"}
        L, m = anchor_vue.marks(context), Vector((event.mouse_region_x, event.mouse_region_y))
        far = lambda o: (q - m).length if (q := location_3d_to_region_2d(context.region, context.region_data, ancre.world(o))) else 1e9
        if not L or min(map(far, L)) > ui(14):          # clic à côté de la cible : sur un autre calque, il devient le calque choisi
            o = under(context, on_plane(context, m.x, m.y))
            if o and o not in L:
                focus(context, o)
                L = anchor_vue.marks(context)
        if not L:
            return {"CANCELLED"}
        self.L = [(o.name, o.matrix_world.inverted_safe(), ancre.world(o)) for o in L]
        a = min(L, key=far)
        self.X, self.Y = _screen(context, a.matrix_world, [ancre.point(a)])
        mark[:] = [ancre.world(o) for o in L]
        return self.begin(context, event, ancre.world(a))

    def aims(self, context):
        return targets(context, [bpy.data.objects[n] for n, *_q in self.L], True)

    def go(self, context, d, on, shift):
        self.w = self.world(context, self.slide(d, on, shift, self.X, self.Y))
        mark[:] = [p + self.w for _n, _i, p in self.L]

    def back(self, context):
        pass

    def done(self, context):
        for n, inv, p in self.L:
            o = bpy.data.objects[n]
            anchor.place(o, inv @ (p + self.w))
            if T():
                anchor.keyed(context, o)
        context.view_layer.update()


class AK_OT_snap(bpy.types.Operator):
    "Aligner : accrocher les calques aux bords, aux centres et aux ancrages des autres, à la compo, aux marges et aux repères. Cmd tenu pendant le geste inverse ce réglage"
    bl_idname = "nemo_kit.snap"
    bl_label = "Aligner pendant les gestes"

    def execute(self, context):
        p = prefs()
        p.snapping = not p.snapping
        for a in reperes.partout(context):
            a.tag_redraw()
        return {"FINISHED"}


def button(lay):
    p = prefs()
    if p:
        lay.operator("nemo_kit.snap", text="", icon="SNAP_ON" if p.snapping else "SNAP_OFF", depress=p.snapping)


def _draw():
    if live:
        p, pink, w, t = Pen(), rgb("FF2E93"), max(1, round(ui(1))), canvas.of(bpy.context)
        for x0, y0, x1, y1 in live:
            x0, y0, x1, y1 = (round(v) for v in (x0, y0, x1, y1))
            t.bar(p, *((x0, y0, x0 + w, y1 + 1) if x0 == x1 else (x0, y0, x1 + 1, y0 + w)), pink)
        with t.draw():
            p.flush()


classes = (AK_OT_move, AK_OT_grow, AK_OT_anchor_drag, AK_OT_snap)
FIND = [("Aligner pendant les gestes", "Snapping, aimant, magnétisme, accrocher, repères", "nemo_kit.snap", {}, 0)]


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
