"""Modifier les lignes, une par une, dans un dessin comme dans un tracé à la plume.
Tirer la ligne n'importe où : le reste suit de moins en moins loin (Rive). Tirer un point : lui et son voisinage. Aimant : tout ce que le cercle attrape (Shapper).
Un trait dessiné à la main a des centaines de points : on n'en montre que quelques-uns, ceux qui font sa forme."""
import math
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, StringProperty
from mathutils import Vector
from . import paint, pen, rig
from .comp import PX
from .gfx import Pen, arc
from .machine import CMD
from .style import ACCENT_HI, rgb
from .tirer import Pull
from .units import T, in_comp

MODES = (("POINTS", "Ligne et points", "Tirer la ligne : elle plie en douceur. Tirer un de ses points : lui seul et ce qui l'entoure. Cmd : déplacer la ligne entière"),
         ("MAGNET", "Aimant", "Pousser tout ce qui est dans le cercle, fort au centre et de moins en moins vers le bord"))
sel = {"o": "", "id": None, "n": 0, "pts": set(), "knots": []}      # la ligne choisie, et ses points choisis
state = {"mouse": None, "hot": None, "box": None, "drag": False}
STEPS = 16
_handle = None
unit = lambda v=1: T().px(v) if T() else v
bell = lambda d: np.where(d < 1, .5 + .5 * np.cos(np.pi * np.minimum(d, 1)), 0.0)


# ---------------------------------------------------------------- les lignes d'un calque
def able(o):
    return o is not None and (o.type == "GREASEPENCIL" or o.type == "CURVE" and bool(o.get("ak_calque")))


def sheets(o, f):
    """Dessins affichés : [(rang du sous-calque, dessin)]"""
    from . import bucket
    out = [(i, bucket.shown(lay, f)) for i, lay in enumerate(o.data.layers) if not lay.hide and not lay.lock]
    return [(i, dr) for i, dr in out if dr is not None and len(dr.strokes)]


def places(dr):
    v = np.empty(len(dr.attributes["position"].data) * 3, np.float32)
    dr.attributes["position"].data.foreach_get("vector", v)
    return v.reshape(-1, 3)


def ranges(dr):
    """Début et fin de chaque trait dans la liste des points"""
    n = np.cumsum([0, *(len(s.points) for s in dr.strokes)])
    return list(zip(n[:-1], n[1:]))


def lines(o, f):
    """Toutes les lignes, en pixels de calque : [{"id", "xy", "closed", "at"}]. at : (segment, place) de chaque point d'une courbe"""
    out = []
    if o.type == "CURVE":
        t = np.linspace(0, 1, STEPS + 1)[:, None]
        for s, q in enumerate(pen.read(o.data)):
            P = [[np.array(v[:2]) * PX for v in p[:3]] for p in q["pts"]]
            xy, at = [], []
            for a, b in pen.segments(q):
                A, B, C, D = P[a][0], P[a][2], P[b][1], P[b][0]
                c = (1 - t) ** 3 * A + 3 * (1 - t) ** 2 * t * B + 3 * (1 - t) * t * t * C + t ** 3 * D
                xy.append(c if not xy else c[1:])
                at += [(a, v) for v in t[:, 0][0 if len(xy) == 1 else 1:]]
            xy = np.concatenate(xy) if xy else np.array([p[0] for p in P]).reshape(-1, 2)
            out.append({"id": s, "xy": xy, "closed": q["closed"], "at": at or [(0, 0.0)] * len(xy)})
        return out
    from . import bucket
    for i, dr in sheets(o, f):
        P, mat, hid = places(dr)[:, :2] * PX, bucket.column(dr, "material_index"), bucket.column(dr, "hide_stroke")
        for k, ((a, b), s) in enumerate(zip(ranges(dr), dr.strokes)):
            if mat[k] != paint.FILL and not hid[k] and b > a:
                out.append({"id": (i, k), "xy": P[a:b], "closed": bool(s.cyclic), "at": None})
    return out


def way(xy, closed):
    """Distance parcourue à chaque point, et longueur totale"""
    d = np.linalg.norm(np.diff(xy, axis=0), axis=1) if len(xy) > 1 else np.zeros(0)
    s = np.concatenate([[0], np.cumsum(d)])
    return s, s[-1] + (np.linalg.norm(xy[0] - xy[-1]) if closed else 0)


def far(s, s0, total, closed):
    d = np.abs(s - s0)
    return np.minimum(d, total - d) if closed else d


def knots(xy, closed, most=14):
    """Les points qui font la forme d'un trait : ses bouts, ses tournants"""
    n = len(xy)
    if n < 4:
        return list(range(n))
    eps = max(np.linalg.norm(np.ptp(xy, axis=0)) * .012, .5)
    while True:
        keep, todo = {0, n - 1}, [(0, n - 1)]
        if closed:
            m = int(np.argmax(np.linalg.norm(xy - xy[0], axis=1)))
            keep, todo = {0, m}, [(0, m), (m, n - 1)]
        while todo:
            a, b = todo.pop()
            if b - a < 2:
                continue
            d, p = xy[b] - xy[a], xy[a + 1:b] - xy[a]
            L = np.linalg.norm(d)
            h = np.abs(p[:, 0] * d[1] - p[:, 1] * d[0]) / L if L > 1e-6 else np.linalg.norm(p, axis=1)
            k = int(np.argmax(h))
            if h[k] > eps:
                k += a + 1
                keep.add(k)
                todo += [(a, k), (k, b)]
        if len(keep) <= most:
            K = sorted(keep)
            break
        eps *= 1.35
    if len(K) == 2:                                     # presque droit : de quoi le plier quand même
        K = sorted({0, n // 4, n // 2, 3 * n // 4, n - 1})
    return K


def points(o, q):
    """Où sont les points modifiables de la ligne q : rangs dans q["xy"]"""
    if o.type == "CURVE":
        n = len(o.data.splines[q["id"]].bezier_points)
        return [min(i * STEPS, len(q["xy"]) - 1) for i in range(n)]
    if sel["id"] != q["id"] or sel["n"] != len(q["xy"]) or not sel["knots"]:
        sel["knots"] = knots(q["xy"], q["closed"])
    return sel["knots"]


# ---------------------------------------------------------------- à l'écran
def project(context, o, P):
    """Points du calque (pixels) → écran"""
    r = context.region
    m = np.array(context.region_data.perspective_matrix @ o.matrix_world)
    P = np.asarray(P, float).reshape(-1, 2) / PX
    v = P @ m[:, :2].T + m[:, 3]
    w = np.where(np.abs(v[:, 3]) < 1e-9, 1e-9, v[:, 3])
    return np.stack(((v[:, 0] / w + 1) * r.width / 2, (v[:, 1] / w + 1) * r.height / 2), 1)


def look(o, P):
    """Les points tels qu'on les voit, une fois pliés par Shapper"""
    return rig.bent(o, P)[0] if rig.pins(o) else np.asarray(P, float).reshape(-1, 2)


def close_to(S, closed, m):
    """(distance, rang du bout de segment, place) du point de la ligne le plus proche de la souris"""
    if len(S) == 1:
        return np.linalg.norm(S[0] - m), 0, 0.0
    A, B = (S, np.roll(S, -1, 0)) if closed else (S[:-1], S[1:])
    d = B - A
    t = np.clip(((m - A) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    h = np.linalg.norm(A + d * t[:, None] - m, axis=1)
    k = int(np.argmin(h))
    return h[k], k, float(t[k])


def layers(context):
    """Le calque choisi d'abord, puis les autres, de haut en bas"""
    o, f = context.object, context.scene.frame_current
    L = [x for x in context.scene.objects if able(x) and x.visible_get() and not x.hide_select]
    return sorted(L, key=lambda x: (not (x == o and x.select_get()), getattr(x, "ak_ordre", 0)))


def under(context, x, y):
    """(calque, ligne, segment, place) sous la souris"""
    m, f = np.array([x, y], float), context.scene.frame_current
    for o in layers(context):
        best = None
        for q in lines(o, f):
            d, k, t = close_to(project(context, o, look(o, q["xy"])), q["closed"], m)
            if d < unit(8) and (best is None or d < best[0]):
                best = d, q, k, t
        if best:
            return o, *best[1:]
    return None


def chosen(context):
    """(calque, ligne) choisie, si elle est encore là"""
    o = bpy.data.objects.get(sel["o"])
    if sel["id"] is None or not able(o) or not o.select_get() or o.hide_select:
        return None
    q = next((q for q in lines(o, context.scene.frame_current) if q["id"] == sel["id"]), None)
    if q is None or len(q["xy"]) != sel["n"]:
        forget()
        return None
    return o, q


def forget():
    sel.update(o="", id=None, n=0, pts=set(), knots=[])


def choose(context, o, q):
    from .tools import focus
    if sel["o"] != o.name or sel["id"] != q["id"] or sel["n"] != len(q["xy"]):
        sel.update(o=o.name, id=q["id"], n=len(q["xy"]), pts=set(), knots=[])
    if context.object != o or not o.select_get() or len(context.selected_objects) > 1:
        focus(context, o)


# ---------------------------------------------------------------- pousser des points, avec un poids chacun
class Push:
    def __init__(self, context, o):
        self.o, self.f, self.grab, self.smooth = o, context.scene.frame_current, None, False
        if o.type == "CURVE":
            self.back = pen.read(o.data)
            R = [np.array([[v[:2] for v in p[:3]] for p in q["pts"]], float).reshape(-1, 3, 2) * PX for q in self.back]
            self.W = [np.zeros((len(q["pts"]), 3)) for q in self.back]
        else:
            from . import anim2d, tween
            ks = anim2d.keys(o)
            k = anim2d.holder(ks, self.f)
            if ks.get(k) == "TWEEN":                    # retoucher un intermédiaire en fait un dessin clé
                tween.promote(o, k)
            self.D = sheets(o, self.f)
            self.back = [places(dr) for _i, dr in self.D]
            R = [b[:, None, :2].astype(float) * PX for b in self.back]
            self.W = [np.zeros((len(b), 1)) for b in self.back]
        self.R, self.spin = R, []
        for r in R:
            _b, a, b = rig.bent(o, r[:, 0]) if len(r) and rig.pins(o) else (0, np.ones(len(r)), np.zeros(len(r)))
            self.spin.append((a, b, np.maximum(a * a + b * b, .05)))

    def slot(self, q):
        """(rang de la liste, premier point, dernier) de la ligne q"""
        if self.o.type == "CURVE":
            return q["id"], 0, len(self.back[q["id"]]["pts"])
        i, k = q["id"]
        n = next(n for n, (j, _dr) in enumerate(self.D) if j == i)
        return n, *ranges(self.D[n][1])[k]

    def pull(self, q, k, t, reach):
        """Tirer la ligne q par le point (segment k, place t) ; reach : portée, en part de sa longueur"""
        s, total = way(q["xy"], q["closed"])
        j = min(k + 1, len(s) - 1)
        s0 = s[k] + ((s[j] if j > k else total) - s[k]) * t
        w = lambda v: bell(far(v, s0, total, q["closed"]) / max(total * reach, 1e-6))
        n, a, b = self.slot(q)
        if self.o.type != "CURVE":
            self.W[n][a:b, 0] = w(s)
            return
        P, m = self.back[n]["pts"], len(self.back[n]["pts"])
        at = [min(i * STEPS, len(s) - 1) for i in range(m)]
        size = {(x, y): (s[(x + 1) * STEPS] if (x + 1) * STEPS < len(s) else total) - s[x * STEPS] for x, y in pen.segments(self.back[n])}
        seg = min(k // STEPS, len(size) - 1)
        u = (k + t) / STEPS - seg                       # place dans la courbe de Bézier
        self.grab = n, seg, (seg + 1) % m, min(max(u, .04), .96)
        for i, p in enumerate(P):
            right = next((v for (x, _y), v in size.items() if x == i), 0)
            left = next((v for (_x, y), v in size.items() if y == i), 0)
            bare = [(p[c] - p[0]).length < 1e-6 for c in (1, 2)]
            here = s[at[i]]
            self.W[n][i] = w(np.array([here, here if bare[0] else here - left / 3, here if bare[1] else here + right / 3]))

    def move(self, d):
        o, D = self.o, []
        for (a, b, n), W in zip(self.spin, self.W):
            v = np.stack([(a * d[0] + b * d[1]) / n, (a * d[1] - b * d[0]) / n], 1) / PX
            D.append(v[:, None] * W[:, :, None])
        if o.type != "CURVE":
            for (_i, dr), back, v in zip(self.D, self.back, D):
                q = back.copy()
                q[:, :2] += v[:, 0]
                dr.attributes["position"].data.foreach_set("vector", q.ravel())
                dr.tag_positions_changed()
            o.data.update_tag()
            o.update_tag()
            return
        out = []
        for q, v in zip(self.back, D):
            out.append({"closed": q["closed"], "pts": [[*(p[c] + Vector((*v[i, c], 0)) for c in range(3)), p[3]] for i, p in enumerate(q["pts"])]})
        if self.grab:
            self.fit(out, d)
        if self.smooth:
            for q, W in zip(out, self.W):
                for i in np.flatnonzero(W[:, 0] > 0):
                    pen.smooth(q, int(i))
        pen.write(o.data, out)

    def fit(self, out, d):
        """La courbe passe exactement sous la souris"""
        n, a, b, t = self.grab
        P, Q = self.back[n]["pts"], out[n]["pts"]
        if (P[a][2] - P[a][0]).length < 1e-6 and (P[b][1] - P[b][0]).length < 1e-6 and max(abs(d)) > 0:      # segment droit : il se courbe
            Q[a][2], Q[b][1] = Q[a][0].lerp(Q[b][0], 1 / 3), Q[a][0].lerp(Q[b][0], 2 / 3)
        B = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3)
        old = [P[a][0], P[a][2], P[b][1], P[b][0]]
        flat = (old[1] - old[0]).length < 1e-6 and (old[2] - old[3]).length < 1e-6
        if flat:
            old[1:3] = old[0].lerp(old[3], 1 / 3), old[0].lerp(old[3], 2 / 3)
        sa, sb, sn = (float(v[a]) for v in self.spin[n])
        aim = sum((v * w for v, w in zip(old, B)), Vector((0, 0, 0))) + Vector(((sa * d[0] + sb * d[1]) / sn / PX, (sa * d[1] - sb * d[0]) / sn / PX, 0))
        for turn in range(3):
            now = sum((v * w for v, w in zip((Q[a][0], Q[a][2], Q[b][1], Q[b][0]), B)), Vector((0, 0, 0)))
            r, k = aim - now, B[1] ** 2 + B[2] ** 2
            Q[a][2], Q[b][1] = Q[a][2] + r * (B[1] / k), Q[b][1] + r * (B[2] / k)
            for i in {a, b} if turn < 2 else ():
                align(Q[i])

    def restore(self):
        self.move(np.zeros(2)) if self.o.type != "CURVE" else pen.write(self.o.data, self.back)

    def done(self, context):
        o = self.o
        if o.type == "CURVE":
            pen.keyed(context, o)
            return
        from . import anim2d, bucket
        if context.scene.ak_pot.follow:
            bucket.refresh(context, o, self.f)
        anim2d.touch(o)


def align(p):
    """Point lisse : ses deux poignées restent dans le même alignement"""
    l, r = p[0] - p[1], p[2] - p[0]
    if p[3] and l.length > 1e-6 and r.length > 1e-6:
        d = l.normalized() + r.normalized()
        if d.length > 1e-6:
            d.normalize()
            p[1], p[2] = p[0] - d * l.length, p[0] + d * r.length


def circle(context, o, p, r, only=None, smooth=False):
    """Aimant : ce que le cercle de rayon r autour de p attrape → Push, ou None"""
    h = Push(context, o)
    if only:
        n0, a0, b0 = h.slot(only)
    some = False
    for n, R in enumerate(h.R):
        if not len(R) or only and n != n0:
            continue
        w = bell(np.linalg.norm(look(o, R[:, 0]) - p, axis=1) / max(r, 1e-6))
        if only:
            w[:a0], w[b0:] = 0, 0
        h.W[n][:] = w[:, None]
        some = some or bool((w > 0).any())
    h.smooth = smooth
    return h if some else None


# ---------------------------------------------------------------- à la souris
class AK_OT_reshape(Pull, bpy.types.Operator):
    "Modifier les lignes. Tirer la ligne : elle plie en douceur. Tirer un point : lui et son voisinage. Maj : plusieurs points. Cmd : la ligne entière. Alt+clic sur un point de plume : angle ou courbe"
    bl_idname = "nemo_kit.reshape"
    bl_label = "Modifier les lignes"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        from .mouse import comp_view
        from . import tools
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
                tools.focus(context, o)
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
        u = tools.under(context, tools.on_plane(context, x, y), {"CURVE", "GREASEPENCIL"})
        tools.focus(context, u) if u else None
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
            p = pen.read(o.data)[q["id"]]["pts"][i]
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
            paths = pen.read(o.data)
            pt = paths[q["id"]]["pts"][i]
            if (pt[1] - pt[0]).length + (pt[2] - pt[0]).length > 1e-5:
                pt[1], pt[2], pt[3] = pt[0].copy(), pt[0].copy(), False
            else:
                pen.smooth(paths[q["id"]], i)
            pen.write(o.data, paths)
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
        pen.write(self.o.data, out)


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
        for a in context.screen.areas:
            if a.type == "VIEW_3D":
                a.tag_redraw()
        return {"FINISHED"}

    def drop(self, context, o, q):
        """Points choisis : ils partent et la ligne se tend. Aucun : la ligne entière part"""
        pts = sorted(sel["pts"], reverse=True)
        if o.type == "CURVE":
            paths = pen.read(o.data)
            if pts and len(pts) < len(paths[q["id"]]["pts"]) - 1:
                for i in pts:
                    pen.remove_point(paths, q["id"], i)
            else:
                paths.pop(q["id"])
            if not paths:
                bpy.data.objects.remove(o)
            else:
                pen.write(o.data, paths)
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
                pt = pen.read(o.data)[q["id"]]["pts"][next(iter(sel["pts"]))]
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
