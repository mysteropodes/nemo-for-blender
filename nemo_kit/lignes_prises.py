"""Les lignes d'un calque : les trouver, les choisir, les pousser"""
import bpy
import numpy as np
from mathutils import Vector
from . import paint, pen, pen_points, rig
from .comp import PX
from .reperes import T
from .traits_points import bell, places, project, ranges

sel = {"o": "", "id": None, "n": 0, "pts": set(), "knots": []}      # la ligne choisie, et ses points choisis
state = {"mouse": None, "hot": None, "box": None, "drag": False}
STEPS = 16
unit = lambda v=1: T().px(v) if T() else v


# ---------------------------------------------------------------- les lignes d'un calque
def able(o):
    return o is not None and (o.type == "GREASEPENCIL" or o.type == "CURVE" and bool(o.get("ak_calque")))


def sheets(o, f):
    """Dessins affichés : [(rang du sous-calque, dessin)]"""
    from . import bucket
    out = [(i, bucket.shown(lay, f)) for i, lay in enumerate(o.data.layers) if not lay.hide and not lay.lock]
    return [(i, dr) for i, dr in out if dr is not None and len(dr.strokes)]


def lines(o, f):
    """Toutes les lignes, en pixels de calque : [{"id", "xy", "closed", "at"}]. at : (segment, place) de chaque point d'une courbe"""
    out = []
    if o.type == "CURVE":
        t = np.linspace(0, 1, STEPS + 1)[:, None]
        for s, q in enumerate(pen_points.read(o.data)):
            P = [[np.array(v[:2]) * PX for v in p[:3]] for p in q["pts"]]
            xy, at = [], []
            for a, b in pen_points.segments(q):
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
    from .outil_actif import focus
    if sel["o"] != o.name or sel["id"] != q["id"] or sel["n"] != len(q["xy"]):
        sel.update(o=o.name, id=q["id"], n=len(q["xy"]), pts=set(), knots=[])
    if context.object != o or not o.select_get() or len(context.selected_objects) > 1:
        focus(context, o)


# ---------------------------------------------------------------- pousser des points, avec un poids chacun
class Push:
    def __init__(self, context, o):
        self.o, self.f, self.grab, self.smooth = o, context.scene.frame_current, None, False
        if o.type == "CURVE":
            self.back = pen_points.read(o.data)
            R = [np.array([[v[:2] for v in p[:3]] for p in q["pts"]], float).reshape(-1, 3, 2) * PX for q in self.back]
            self.W = [np.zeros((len(q["pts"]), 3)) for q in self.back]
        else:
            from . import anim2d, tween_coupe
            ks = anim2d.keys(o)
            k = anim2d.holder(ks, self.f)
            if ks.get(k) == "TWEEN":                    # retoucher un intermédiaire en fait un dessin clé
                tween_coupe.promote(o, k)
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
        size = {(x, y): (s[(x + 1) * STEPS] if (x + 1) * STEPS < len(s) else total) - s[x * STEPS] for x, y in pen_points.segments(self.back[n])}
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
        pen_points.write(o.data, out)

    def grip(self, s, i, c, d, alone):
        """Tirer la poignée c (1 gauche, 2 droite) du point i du tracé s. alone : l'autre côté ne suit plus"""
        out = [{"closed": q["closed"], "pts": [[*(v.copy() for v in p[:3]), p[3]] for p in q["pts"]]} for q in self.back]
        p, a, b, n = out[s]["pts"][i], *(v[i] for v in self.spin[s])
        p[c] += Vector(((a * d[0] + b * d[1]) / n / PX, (a * d[1] - b * d[0]) / n / PX, 0))
        o = 3 - c
        if alone:
            p[3] = False
        elif p[3] and (p[c] - p[0]).length > 1e-6:
            p[o] = p[0] - (p[c] - p[0]).normalized() * (p[o] - p[0]).length
        pen_points.write(self.o.data, out)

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
        self.move(np.zeros(2)) if self.o.type != "CURVE" else pen_points.write(self.o.data, self.back)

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
