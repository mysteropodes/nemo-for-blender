"""Physique 2D : les calques choisis tombent, roulent, se cognent et s'empilent. Le résultat est écrit en clés de position et de rotation, allégées, faciles à retoucher.
Le moteur est écrit ici : corps rigides ronds ou convexes, chocs par impulsions, frottement."""
import json
import math
import random
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty
from mathutils import Vector
from mathutils.geometry import convex_hull_2d
from . import ancre, bench, cadres, expr_notes, exprs, follow, liens_lus, physique_cles, traj_cles
from .comp import size_units
from .physique_notes import KEEP
from .reperes import ROT, T

ROLE = "ak_physique"
STEP, PASS = 10, 12                                     # pas de calcul par image, passes de résolution par pas


class AK_Physics(bpy.types.PropertyGroup):
    gravity: FloatProperty(name="Gravité", description="100 : une chute naturelle. 0 : en apesanteur. Négatif : vers le haut", default=100, soft_min=-200, soft_max=300, precision=0, step=100)
    wind: FloatProperty(name="Vent", description="Poussée sur le côté, en % d'une chute naturelle", default=0, soft_min=-100, soft_max=100, precision=0, step=100)
    bounce: FloatProperty(name="Rebond", description="0 : s'arrête net. 100 : rebondit sans rien perdre", default=30, min=0, max=100, precision=0, step=100)
    friction: FloatProperty(name="Frottement", default=40, min=0, max=100, precision=0, step=100)
    speed: FloatProperty(name="Élan", description="Vitesse de départ au hasard, en pixels par seconde", default=0, min=0, soft_max=2000, precision=0, step=100)
    spin: BoolProperty(name="Rotation", description="Les calques peuvent tourner", default=True)
    floor: BoolProperty(name="Sol", default=True)
    sides: BoolProperty(name="Murs", default=True)
    roof: BoolProperty(name="Plafond")
    tol: FloatProperty(name="Précision", description="Écart permis avec le calcul, en pixels. Plus grand : moins de clés", default=.6, min=.05, max=10, precision=2, step=10)


# ---------------------------------------------------------------- le moteur
class Body:
    """Un corps : rond (r) ou convexe (pts, dans le sens inverse des aiguilles d'une montre, autour du centre de gravité)"""
    __slots__ = ("x", "y", "a", "vx", "vy", "w", "im", "ii", "r", "pts", "nor", "W", "N", "reach", "off", "obj", "round")

    def __init__(self, x, y, a, pts=None, r=0.0, still=False):
        self.x, self.y, self.a, self.vx, self.vy, self.w, self.r, self.pts, self.round = x, y, a, 0.0, 0.0, 0.0, r, pts, pts is None
        if pts:
            m = i = 0.0
            for (px, py), (qx, qy) in zip(pts, pts[1:] + pts[:1]):
                c = px * qy - py * qx
                m += c / 2
                i += c * (px * px + py * py + px * qx + py * qy + qx * qx + qy * qy) / 12
            self.reach = max(math.hypot(*p) for p in pts)
            E = [(qx - px, qy - py) for (px, py), (qx, qy) in zip(pts, pts[1:] + pts[:1])]
            self.nor = [(ey / (l := math.hypot(ex, ey)), -ex / l) for ex, ey in E]
        else:
            m, self.reach, self.nor = math.pi * r * r, r, []
            i = m * r * r / 2
        self.im, self.ii = (0.0, 0.0) if still else (1 / max(m, 1e-9), 1 / max(i, 1e-12))
        self.place()

    def place(self):
        c, s = math.cos(self.a), math.sin(self.a)
        if self.pts:
            self.W = [(self.x + c * px - s * py, self.y + s * px + c * py) for px, py in self.pts]
            self.N = [(c * nx - s * ny, s * nx + c * ny) for nx, ny in self.nor]


def _apart(A, B):
    """Meilleur axe de séparation parmi les faces de A : (écart, face)"""
    best, at = -1e18, 0
    for i, ((nx, ny), (px, py)) in enumerate(zip(A.N, A.W)):
        d = min((qx - px) * nx + (qy - py) * ny for qx, qy in B.W)
        if d > best:
            best, at = d, i
            if d > 0:
                break
    return best, at


def touch(A, B):
    """(normale de A vers B, [(point, enfoncement, repère)]) ou None"""
    if A.round and B.round:
        dx, dy = B.x - A.x, B.y - A.y
        d = math.hypot(dx, dy)
        if d >= A.r + B.r:
            return None
        n = (dx / d, dy / d) if d > 1e-9 else (0.0, 1.0)
        return n, [((A.x + n[0] * A.r, A.y + n[1] * A.r), A.r + B.r - d, 0)]
    if A.round:
        q = touch(B, A)
        return q and ((-q[0][0], -q[0][1]), q[1])
    if B.round:
        best, at = -1e18, 0
        for i, ((nx, ny), (px, py)) in enumerate(zip(A.N, A.W)):
            d = (B.x - px) * nx + (B.y - py) * ny
            if d > best:
                best, at = d, i
        if best > B.r:
            return None
        p, q = A.W[at], A.W[(at + 1) % len(A.W)]
        ex, ey = q[0] - p[0], q[1] - p[1]
        t = min(1.0, max(0.0, ((B.x - p[0]) * ex + (B.y - p[1]) * ey) / (ex * ex + ey * ey)))
        cx, cy = p[0] + t * ex, p[1] + t * ey
        if best <= 0 or 0 < t < 1:
            n = A.N[at]
            return n, [((B.x - n[0] * B.r, B.y - n[1] * B.r), B.r - best, 0)]
        d = math.hypot(B.x - cx, B.y - cy)
        return None if d > B.r else (((B.x - cx) / d, (B.y - cy) / d), [((cx, cy), B.r - d, 0)])
    a, i = _apart(A, B)
    if a > 0:
        return None
    b, j = _apart(B, A)
    if b > 0:
        return None
    R, I, k, flip = (A, B, i, False) if a >= b - 1e-4 else (B, A, j, True)      # la face de référence, et le corps qui la touche
    n = R.N[k]
    f = min(range(len(I.N)), key=lambda m: I.N[m][0] * n[0] + I.N[m][1] * n[1])
    P = [(*I.W[f], f), (*I.W[(f + 1) % len(I.W)], (f + 1) % len(I.W))]
    p, q = R.W[k], R.W[(k + 1) % len(R.W)]
    l = math.hypot(q[0] - p[0], q[1] - p[1])
    tx, ty = (q[0] - p[0]) / l, (q[1] - p[1]) / l
    for sx, sy, c in ((tx, ty, -(p[0] * tx + p[1] * ty)), (-tx, -ty, q[0] * tx + q[1] * ty)):    # garde la partie en face
        D = [x * sx + y * sy + c for x, y, _m in P]
        if D[0] < 0 and D[1] < 0:
            return None
        if D[0] * D[1] < 0:
            u = D[0] / (D[0] - D[1])
            m = (P[0][0] + u * (P[1][0] - P[0][0]), P[0][1] + u * (P[1][1] - P[0][1]))
            z = 0 if D[0] < 0 else 1
            P[z] = (*m, P[z][2])
    C = [((x, y), d, m + 100 * k) for x, y, m in P if (d := (p[0] - x) * n[0] + (p[1] - y) * n[1]) >= 0]
    return (((-n[0], -n[1]) if flip else n), C) if C else None


class World:
    def __init__(self, g, bounce, friction, spin=True):
        self.g, self.e, self.mu, self.spin, self.B, self.memo = g, bounce, friction, spin, [], {}

    def step(self, dt):
        B, fresh, C = self.B, {}, []
        for b in B:
            if b.im:
                b.vx += self.g[0] * dt
                b.vy += self.g[1] * dt
        O = sorted(range(len(B)), key=lambda i: B[i].x - B[i].reach)
        for u, i in enumerate(O):                       # seulement les paires proches
            a = B[i]
            for j in O[u + 1:]:
                b = B[j]
                if b.x - b.reach > a.x + a.reach:
                    break
                if a.im + b.im == 0 or abs(a.y - b.y) > a.reach + b.reach:
                    continue
                q = touch(a, b)
                if q:
                    (nx, ny), P = q
                    for (px, py), deep, tag in P:
                        rax, ray, rbx, rby = px - a.x, py - a.y, px - b.x, py - b.y
                        kn = a.im + b.im + (rax * ny - ray * nx) ** 2 * a.ii + (rbx * ny - rby * nx) ** 2 * b.ii
                        kt = a.im + b.im + (rax * nx + ray * ny) ** 2 * a.ii + (rbx * nx + rby * ny) ** 2 * b.ii
                        v = (b.vx - b.w * rby - a.vx + a.w * ray) * nx + (b.vy + b.w * rbx - a.vy - a.w * rax) * ny
                        rest = -self.e * v if v < -max(.25, 2.2 * dt * math.hypot(*self.g)) else 0.0
                        push = .2 * max(0.0, deep - .004) / dt
                        jn, jt = self.memo.get((i, j, tag), (0.0, 0.0))
                        c = [a, b, nx, ny, rax, ray, rbx, rby, 1 / kn, 1 / kt, max(rest, min(push, 2.0)), jn, jt, (i, j, tag)]
                        self.hit(c, jn, jt)
                        C.append(c)
        for _p in range(PASS):
            for c in C:
                a, b, nx, ny, rax, ray, rbx, rby, mn, mt, aim, jn, jt, _k = c
                vx, vy = b.vx - b.w * rby - a.vx + a.w * ray, b.vy + b.w * rbx - a.vy - a.w * rax
                t = min(self.mu * jn, max(-self.mu * jn, jt - (vy * nx - vx * ny) * mt))
                self.hit(c, 0, t - jt)
                c[12] = t
                vx, vy = b.vx - b.w * rby - a.vx + a.w * ray, b.vy + b.w * rbx - a.vy - a.w * rax
                n = max(0.0, jn - (vx * nx + vy * ny - aim) * mn)
                self.hit(c, n - jn, 0)
                c[11] = n
        for c in C:
            fresh[c[13]] = c[11], c[12]
        self.memo = fresh
        for b in B:
            b.x += b.vx * dt
            b.y += b.vy * dt
            b.a += b.w * dt if self.spin or not b.im else 0
            b.place()

    def hit(self, c, n, t):
        a, b, nx, ny, rax, ray, rbx, rby = c[:8]
        px, py = n * nx - t * ny, n * ny + t * nx
        a.vx -= px * a.im
        a.vy -= py * a.im
        b.vx += px * b.im
        b.vy += py * b.im
        if self.spin:
            a.w -= (rax * py - ray * px) * a.ii
            b.w += (rbx * py - rby * px) * b.ii


# ---------------------------------------------------------------- des calques aux corps
def _round(P):
    """Rayon si ces points forment un cercle"""
    if len(P) < 12:
        return 0
    cx, cy = (min(p[0] for p in P) + max(p[0] for p in P)) / 2, (min(p[1] for p in P) + max(p[1] for p in P)) / 2
    R = [math.hypot(p[0] - cx, p[1] - cy) for p in P]
    return (sum(R) / len(R), cx, cy) if max(R) - min(R) < .02 * max(R) else 0


def body(o, M, still):
    """Le corps d'un calque, tel qu'il est avec la matrice M"""
    P = [p for n in range(len(o.data.splines)) for L in follow.pieces(o, n) for p in L] if o.type == "CURVE" else []
    P = P or [Vector((x, y, 0)) for x, y in {(round(c.x, 6), round(c.y, 6)) for c in cadres.box(o)}]
    P = [M @ Vector((p.x, p.y, 0)) for p in P]
    P = list({(round(p.x, 5), round(p.y, 5)) for p in P})
    (ox, oy, _oz), a = M.translation if still else M @ ancre.point(o), math.atan2(M[1][0], M[0][0])      # la position écrite est celle du point d'ancrage
    q = _round(P)
    if q:
        b = Body(q[1], q[2], a, r=q[0], still=still)
    else:
        H = [P[i] for i in convex_hull_2d(P)]
        if len(H) < 3:
            return None
        if sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(H, H[1:] + H[:1])) < 0:
            H.reverse()
        span = max(max(p[k] for p in H) - min(p[k] for p in H) for k in (0, 1))
        slim = True
        while slim and len(H) > 4:                      # une courbe donne trop de facettes : on garde l'allure
            A = [abs((H[i][0] - H[i - 2][0]) * (H[i - 1][1] - H[i - 2][1]) - (H[i][1] - H[i - 2][1]) * (H[i - 1][0] - H[i - 2][0])) for i in range(len(H))]
            i = min(range(len(H)), key=A.__getitem__)
            slim = A[i] < span * span * (.004 if len(H) > 16 else .0004)
            if slim:
                H.pop(i - 1)
        s = sx = sy = 0.0
        for p, r in zip(H, H[1:] + H[:1]):
            c = p[0] * r[1] - p[1] * r[0]
            s, sx, sy = s + c, sx + (p[0] + r[0]) * c, sy + (p[1] + r[1]) * c
        if s < 1e-9:
            return None
        gx, gy = sx / (3 * s), sy / (3 * s)
        c, d = math.cos(-a), math.sin(-a)
        b = Body(gx, gy, a, [(c * (x - gx) - d * (y - gy), d * (x - gx) + c * (y - gy)) for x, y in H], still=still)
    c, d = math.cos(-a), math.sin(-a)
    b.off, b.obj = (c * (ox - b.x) - d * (oy - b.y), d * (ox - b.x) + c * (oy - b.y)), o     # où est le point d'ancrage, vu du centre de gravité
    return b


def walls(s, q):
    w, h = size_units(s)
    big = 20.0
    box = lambda x, y, a, b: Body(x, y, 0.0, [(-a, -b), (a, -b), (a, b), (-a, b)], still=True)
    out = [box(0, -h / 2 - big, w + 60, big)] if q.floor else []
    out += [box(0, h / 2 + big, w + 60, big)] if q.roof else []
    out += [box(x * (w / 2 + big), 0, big, h + 60) for x in (-1, 1)] if q.sides else []
    return out


def simulate(s, q, L, still, a, b, progress=None):
    """→ {calque: tableau (image, [x, y, angle])}"""
    fps = bench.fps(s)
    W = World((9.81 * q.wind / 100, -9.81 * q.gravity / 100), q.bounce / 100, q.friction / 100, q.spin)
    W.B = walls(s, q)
    out, rnd = {}, random.Random(len(L) * 31 + 7)
    for o in L:
        d = body(o, exprs.matrix(o, a), False)
        if d is None:
            continue
        if q.speed:
            t, v = rnd.uniform(0, math.tau), q.speed / 100 * rnd.uniform(.5, 1)
            d.vx, d.vy, d.w = v * math.cos(t), v * math.sin(t), rnd.uniform(-3, 3) * q.spin
        W.B.append(d)
        out[o] = []
    K = []
    for o in still:                                     # un obstacle animé pousse les autres
        d = body(o, exprs.matrix(o, a), True)
        if d:
            K.append(d)
            W.B.append(d)
    note = lambda: [out[d.obj].append((d.x + math.cos(d.a) * d.off[0] - math.sin(d.a) * d.off[1], d.y + math.sin(d.a) * d.off[0] + math.cos(d.a) * d.off[1], d.a)) for d in W.B if hasattr(d, "obj") and d.im]
    note()
    dt = 1 / fps / STEP
    for f in range(a + 1, b + 1):
        for d in K:
            M = exprs.matrix(d.obj, f)
            r = math.atan2(M[1][0], M[0][0])
            r = d.a + (r - d.a + math.pi) % math.tau - math.pi
            c, e = math.cos(r), math.sin(r)
            x, y = M.translation.x - c * d.off[0] + e * d.off[1], M.translation.y - e * d.off[0] - c * d.off[1]
            d.vx, d.vy, d.w = (x - d.x) * fps, (y - d.y) * fps, (r - d.a) * fps
        for _k in range(STEP):
            W.step(dt)
        note()
        if progress:
            progress(f)
    return {o: np.array(V) for o, V in out.items()}


def write(s, o, V, a, tol):
    """Les clés du calque, dans le repère de son parent"""
    F = np.arange(a, a + len(V)).astype(float)
    P, R = V[:, :2].copy(), V[:, 2] - V[0, 2] + o.rotation_euler.z
    if o.parent:
        turn = []
        for n in range(len(V)):
            M = (exprs.matrix(o.parent, a + n) @ o.matrix_parent_inverse).inverted_safe()
            v = M @ Vector((*P[n], 0))
            P[n] = v.x, v.y
            turn.append(math.atan2(M[1][0], M[0][0]))   # et la rotation du parent se retire
        R += np.unwrap(turn) - turn[0]
    d = o.delta_location
    P -= (d.x, d.y)
    far = np.hypot(*(P[:, None] - P[None])[..., :].reshape(-1, 2).T).max() if len(P) < 400 else 9
    for i, Y in ((0, P[:, 0]), (1, P[:, 1])):
        bench.write(o, "location", i, bench.fit(F, Y, tol / 100, bench.breaks(Y, max(tol / 100, far * .002))))
    if np.ptp(R) > 1e-4:
        bench.write(o, ROT, 2, bench.fit(F, R, math.radians(max(.15, tol / 2)), bench.breaks(R, math.radians(1))))


def undo(o):
    """Le calque reprend la place et les clés qu'il avait avant sa dernière simulation → ce qui était noté avant elle"""
    d = json.loads(o.pop(KEEP))
    physique_cles.restore(o, d.get("k", []))
    o.location.xy, o.rotation_euler.z = d["p"], d["r"]
    return d.get("avant")


class AK_OT_physics(bench.Op, bpy.types.Operator):
    "Simuler puis écrire les clés, de l'image courante à la fin de la compo. Les calques gardent leur place de départ"
    bl_idname = "nemo_kit.physics"
    bl_label = "Simuler"

    def execute(self, context):
        s = context.scene
        q, a, b = s.ak_physics, s.frame_current, s.frame_end
        ok = lambda o: o.type in {"CURVE", "FONT", "MESH", "GREASEPENCIL"}
        still = [o for o in s.objects if o.get(ROLE) == "STILL" and ok(o) and o.ak_visible]
        P = [o for o in bench.picked(context) if ok(o) and o not in still]
        L = [o for o in P if not (any(expr_notes.on(o, p) or liens_lus.drivers(o, p) for p in ("location", ROT)) or traj_cles.on(o) or follow.spec(o))]
        if not P:
            return self.no("Sélectionner les calques qui doivent tomber")
        if not L:
            return self.no("Ces calques suivent une expression ou une trajectoire : elle empêcherait la chute")
        if len(L) > 80:
            return self.no(f"{len(L)} calques : 80 au plus à la fois")
        if b - a < 5:
            return self.no("Il reste trop peu d'images : placer le temps au début de la chute")
        for o in L:                                     # une nouvelle simulation repart des mêmes places
            if KEEP in o and a == json.loads(o[KEEP])["a"]:
                before = undo(o)
                if before:
                    o[KEEP] = json.dumps(before)
        s.frame_set(a)
        context.view_layer.update()
        rest = {o: {"a": a, "p": list(o.location.xy), "r": o.rotation_euler.z, "k": physique_cles.read(o), "avant": json.loads(o[KEEP]) if KEEP in o else None} for o in L}
        wm = context.window_manager
        wm.progress_begin(a, b)
        R = simulate(s, q, L, still, a, b, wm.progress_update)
        wm.progress_end()
        n = 0
        for o, V in R.items():
            left = physique_cles.cut(o, a, s.frame_start)
            o[KEEP] = json.dumps(rest[o])
            write(s, o, V, a, q.tol)
            physique_cles.join(o, a, left)
            n += sum(len(fc.keyframe_points) for p in ("location", ROT) for fc in T().curves_for(o, p))
        s.frame_set(a)
        bench.redraw()
        self.report({"INFO"}, f"{len(R)} calques, {b - a} images, {n} clés" + (f". {len(P) - len(L)} laissé(s) : expression ou trajectoire" if len(P) > len(L) else ""))
        return {"FINISHED"}


class AK_OT_physics_role(bench.Op, bpy.types.Operator):
    "Obstacle : les autres calques se cognent dessus. S'il est animé, il les pousse"
    bl_idname = "nemo_kit.physics_role"
    bl_label = "Obstacle"
    do: EnumProperty(items=[("STILL", "Obstacle", "Les autres calques se cognent dessus. S'il est animé, il les pousse"), ("CLEAR", "Enlever la physique", "Enlève les clés de la simulation et l'obstacle ; les calques reprennent leur place de départ")])

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def execute(self, context):
        L = bench.picked(context)
        if not L:
            return self.no("Sélectionner d'abord des calques")
        if self.do == "STILL":
            on = not all(o.get(ROLE) == "STILL" for o in L)
            for o in L:
                if on:
                    o[ROLE] = "STILL"
                else:
                    del o[ROLE]
            self.report({"INFO"}, f"{len(L)} obstacle(s)" if on else "Ce ne sont plus des obstacles")
        else:
            for o in L:
                o.pop(ROLE, None)
                while KEEP in o:                        # plusieurs simulations à la suite : jusqu'aux clés d'avant la première
                    before = undo(o)
                    if before:
                        o[KEEP] = json.dumps(before)
        bench.redraw()
        return {"FINISHED"}


class Pane(bench.Pane):
    bl_label = "Physique 2D"

    def draw(self, context):
        l, q, L = self.layout, context.scene.ak_physics, context.selected_objects
        c = bench.split(l)
        for k in ("gravity", "bounce", "friction", "speed", "wind"):
            c.prop(q, k)
        r = l.row(align=True)
        for k in ("floor", "sides", "roof", "spin"):
            r.prop(q, k, toggle=True)
        bench.split(l).prop(q, "tol")
        r = l.row(align=True)
        r.scale_y = 1.25
        r.operator("nemo_kit.physics", text="Simuler", icon="PHYSICS")
        r.operator("nemo_kit.physics_role", text="Obstacle", depress=bool(L) and all(o.get(ROLE) == "STILL" for o in L)).do = "STILL"
        r.operator("nemo_kit.physics_role", text="", icon="X").do = "CLEAR"


FIND = [("Physique : faire tomber les calques", "Newton, physics, gravity, gravité, chute, collisions, rigid body, simulation", "nemo_kit.physics", {}, 0), ("Physique : obstacle", "Static body, collider, sol, mur", "nemo_kit.physics_role", {"do": "STILL"}, 0), ("Physique : enlever", "Remove physics, clear simulation", "nemo_kit.physics_role", {"do": "CLEAR"}, 0)]
classes = (AK_Physics, AK_OT_physics, AK_OT_physics_role)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_physics = PointerProperty(type=AK_Physics)


def unregister():
    del bpy.types.Scene.ak_physics
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
