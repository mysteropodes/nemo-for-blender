"""Aides de clés : dépassement, rebond, anticipation, étirement selon la vitesse, et allègement des clés trop nombreuses.
Tout devient de vraies clés, posées aux moments qui comptent, faciles à retoucher ou à enlever."""
import math
import bpy
import numpy as np
from bpy.props import EnumProperty, FloatProperty, IntProperty, PointerProperty
from . import bench, drawings, expr_notes, trace, traj_cles
from .reperes import ROT, T


class AK_Spring(bpy.types.PropertyGroup):
    amount: FloatProperty(name="Dépassement", description="En % du déplacement", default=8, min=0, soft_max=50, precision=0, step=100)
    swings: IntProperty(name="Allers-retours", description="1 : dépasse une fois puis se pose", default=1, min=1, max=8)
    time: IntProperty(name="Durée", description="Images entre l'arrivée et l'arrêt", default=12, min=3, soft_max=60)
    bounce: FloatProperty(name="Élasticité", description="Vitesse gardée à chaque rebond, en %", default=45, min=5, max=90, precision=0, step=100)
    hops: IntProperty(name="Rebonds", default=3, min=1, max=10)
    wind: FloatProperty(name="Recul", description="En % du déplacement", default=10, min=0, soft_max=50, precision=0, step=100)
    before: IntProperty(name="Durée du recul", description="Images ajoutées avant le départ", default=6, min=1, soft_max=30)
    stretch: FloatProperty(name="Étirement", description="Allongement à la vitesse la plus forte, en %. Le calque s'affine d'autant", default=20, min=0, soft_max=100, precision=0, step=100)
    tol: FloatProperty(name="Écart permis", description="En pixels, degrés ou %. Plus grand : moins de clés", default=.5, min=.01, soft_max=10, precision=2, step=10)


# ---------------------------------------------------------------- quelles clés
def able(o, p):
    return p != trace.PATH and not (p == "location" and traj_cles.KEY in o) and not expr_notes.on(o, p)


def groups(context):
    """{(calque, propriété): (courbes, instants des clés choisies)} ; sans clé choisie, la dernière arrivée de chaque propriété"""
    L = bench.picked(context, True)
    out = {}
    picked = any(k.select_control_point for fc in T().all_curves(L) if not drawings.mine(fc) for k in fc.keyframe_points)
    for o in L:
        for p in dict.fromkeys(fc.data_path for fc in T().curves_of(o)):
            F = [fc for fc in T().curves_for(o, p) if len(fc.keyframe_points)]
            if not able(o, p) or not F:
                continue
            X = {round(k.co.x, 3) for fc in F for k in fc.keyframe_points if k.select_control_point} if picked else set()
            if not picked:
                ends = [round(b.co.x, 3) for fc in F for a, b in zip(fc.keyframe_points, list(fc.keyframe_points)[1:]) if abs(a.co.y - b.co.y) > 1e-6]
                X = {max(ends)} if ends else set()
            if X:
                out[o, p] = F, sorted(X)
    return out


def _near(fc, x):
    """(clé avant, clé à x, clé après)"""
    P = list(fc.keyframe_points)
    i = next((n for n, k in enumerate(P) if abs(k.co.x - x) < .02), None)
    return (P[i - 1] if i else None, P[i], P[i + 1] if i + 1 < len(P) else None) if i is not None else (None, None, None)


def _add(fc, K):
    """Ajoute des clés [(x, valeur, pente gauche, pente droite)], poignées au tiers"""
    for x, v, *_s in K:
        fc.keyframe_points.insert(x, v, options={"FAST"})
    P = fc.keyframe_points
    P.sort()
    D = {round(k[0], 2): k for k in K}
    L = list(P)
    for i, q in enumerate(L):
        k = D.get(round(q.co.x, 2))
        if k:
            q.interpolation, q.handle_left_type, q.handle_right_type = "BEZIER", "FREE", "FREE"
            a, b = (q.co.x - L[i - 1].co.x) / 3 if i else 1, (L[i + 1].co.x - q.co.x) / 3 if i + 1 < len(L) else 1
            q.handle_left, q.handle_right = (k[0] - a, k[1] - k[2] * a), (k[0] + b, k[1] + k[3] * b)
    fc.update()


def _arrivals(context, room):
    """Chaque arrivée où la valeur s'arrête ensuite assez longtemps : (calque, propriété, courbes, instant)"""
    out, full = [], 0
    for (o, p), (F, X) in groups(context).items():
        for x in X:
            N = [_near(fc, x) for fc in F]
            if not any(a and b and abs(a.co.y - b.co.y) > 1e-6 for a, b, _c in N):
                continue
            if any(c and (c.co.x < x + room - .01 or abs(c.co.y - b.co.y) > 1e-6) for _a, b, c in N if b):
                full += 1
                continue
            out.append((o, p, F, x))
    return out, full


# ---------------------------------------------------------------- les gestes
def overshoot(fc, x, q):
    a, b, _c = _near(fc, x)
    if not a or not b:
        return
    d, n = b.co.y - a.co.y, q.swings
    if abs(d) < 1e-9:
        return
    u = q.time / (2 * n + 1)                            # un quart d'aller-retour pour partir, puis des moitiés
    X = [x + max(1, round(u * (2 * i + 1))) for i in range(n)] + [x + q.time]
    A = [d * q.amount / 100 * (-.45) ** i for i in range(n)] + [0.0]
    v = 1.5 * A[0] / (X[0] - x)                         # la vitesse avec laquelle on traverse l'arrivée
    keep = b.co.x - b.handle_left.x if b.interpolation == "BEZIER" else 0
    w = b.co.x - a.co.x
    b.interpolation = "BEZIER"
    if a.interpolation == "BEZIER":
        l = min(max(keep, w / 3), abs(d) * .6 / max(abs(v), 1e-9), w * .6)
        b.handle_left_type = "FREE"
        b.handle_left = (b.co.x - l, b.co.y - v * l)
    b.handle_right_type = "FREE"
    base, bx = b.co.y, b.co.x
    _add(fc, [(t, base + s, 0, 0) for t, s in zip(X, A)])
    _a, b, _c = _near(fc, bx)
    r = (X[0] - bx) / 3
    b.handle_right_type, b.handle_right = "FREE", (bx + r, base + v * r)
    fc.update()


def bounce(fc, x, q):
    a, b, _c = _near(fc, x)
    if not a or not b:
        return
    d, T0, e = b.co.y - a.co.y, b.co.x - a.co.x, q.bounce / 100
    if abs(d) < 1e-9:
        return
    ax, ay, base = a.co.x, a.co.y, b.co.y
    a.interpolation, a.handle_right_type, b.handle_left_type = "BEZIER", "FREE", "FREE"     # la chute : une parabole
    a.handle_right, b.handle_left = (ax + T0 / 3, ay), (x - T0 / 3, base - 2 * d / 3)
    K, t, h, D = [], x, -d * e * e, T0 * e
    for _n in range(q.hops):
        D = max(D, 1)
        top, end = t + round(D), t + 2 * round(D)
        s = 2 * h / (top - t)
        K += [(t, base, -s0 if K else 2 * d / T0, s), (top, base + h, 0, 0)]
        s0, t, h, D = s, end, h * e * e, D * e
    K.append((t, base, -s0, 0))
    _add(fc, K)


def hops_time(fc_w, q):
    """Images que prennent les rebonds après une chute de fc_w images"""
    D, t = fc_w * q.bounce / 100, 0
    for _n in range(q.hops):
        t += 2 * round(max(D, 1))
        D *= q.bounce / 100
    return t


def windup(fc, x, q):
    """x : la clé d'arrivée. Le départ recule d'abord, juste avant de partir"""
    a, b, _c = _near(fc, x)
    if not a or not b or abs(b.co.y - a.co.y) < 1e-9:
        return False
    ax, ay, d = a.co.x, a.co.y, b.co.y - a.co.y
    P = list(fc.keyframe_points)
    i = next(n for n, k in enumerate(P) if k == a)
    if i and P[i - 1].co.x > ax - q.before - .01:
        return False
    r = a.handle_right.x - ax
    _add(fc, [(ax - q.before, ay, 0, 0), (ax, ay - d * q.wind / 100, 0, 0)])
    a, _b, _c = _near(fc, ax)
    a.handle_right = (ax + max(r, 1), a.co.y)
    return True


def lengthen(o, s, q):
    """Clés d'échelle : le calque s'allonge le long de son trajet quand il va vite"""
    F = {fc.array_index: fc for fc in T().curves_for(o, "location")}
    if not F or not able(o, "location") or not able(o, "scale"):
        return "sans clés de position"
    if any(T().curves_for(o, "scale")):
        return "échelle déjà animée"
    X = [k.co.x for fc in F.values() for k in fc.keyframe_points]
    a, b = math.floor(min(X)), math.ceil(max(X))
    if b - a < 3:
        return "trajet trop court"
    f = np.arange(a, b + 1)
    P = np.array([[F[i].evaluate(x) if i in F else o.location[i] for x in f] for i in (0, 1)])
    ang = o.rotation_euler.z
    V = np.gradient(P, axis=1)
    V = np.array([V[0] * math.cos(ang) + V[1] * math.sin(ang), V[1] * math.cos(ang) - V[0] * math.sin(ang)])      # dans le sens du calque
    top = np.hypot(*V).max()
    if top < 1e-6:
        return "ne bouge pas"
    k = 1 + q.stretch / 100 * (np.abs(V[0]) - np.abs(V[1])) / top * np.hypot(*V) / np.maximum(np.abs(V[0]) + np.abs(V[1]), 1e-9)
    k[0] = k[-1] = 1
    for i, Y in ((0, k), (1, 1 / k)):
        bench.write(o, "scale", i, bench.fit(f, Y * o.scale[i], .004 * abs(o.scale[i]), bench.breaks(Y, .01)))
    return ""


def unit(p):
    return .01 if p in {"location", "scale"} else math.pi / 180 if p == ROT else 1.0


def lighten(fc, p, tol, span=None):
    """Remplace les clés d'une courbe par le moins de clés possible → (avant, après)"""
    X = [k.co.x for k in fc.keyframe_points]
    a, b = span or (X[0], X[-1])
    n = sum(a - .01 <= x <= b + .01 for x in X)
    if n < 3 or b - a < 2:
        return n, n
    f = np.arange(round(a), round(b) + 1).astype(float)
    V = np.array([fc.evaluate(x) for x in f])
    e = tol * unit(p)
    K = bench.fit(f, V, e, bench.breaks(V, e))
    outside = span and any(not a - .01 <= x <= b + .01 for x in X)
    if outside:                                         # des clés avant ou après la sélection : les deux bords restent, avec leur côté extérieur
        if len(K) == 1:
            K = [K[0], (f[-1], float(V[-1]), 0.0, 0.0, f[-1] - f[0], 1.0)]
            K[0] = (*K[0][:5], f[-1] - f[0])
        near = lambda x: min(fc.keyframe_points, key=lambda k: abs(k.co.x - x))
        side = lambda k: (k.interpolation, k.easing, k.back, k.amplitude, k.period, tuple(k.handle_left), tuple(k.handle_right), k.handle_left_type, k.handle_right_type)
        A, B = side(near(a)), side(near(b))
        around = [(k.co.x, tuple(k.handle_left), tuple(k.handle_right)) for k in fc.keyframe_points if not a - .01 <= k.co.x <= b + .01]
        K[0], K[-1] = (a, fc.evaluate(a), *K[0][2:]), (b, fc.evaluate(b), *K[-1][2:])
    if len(K) >= n:
        return n, n
    if len(K) == 1:
        K = [K[0]]
    bench.put(fc, K, (a, b))
    if outside:
        near(a).handle_left = A[5]
        k = near(b)
        k.interpolation, k.easing, k.back, k.amplitude, k.period = B[:5]
        k.handle_right = B[6]
        for x, hl, hr in around:                        # Blender les retouche en insérant une clé
            k = near(x)
            k.handle_left, k.handle_right = hl, hr
        fc.update()
    return n, len(K)


DO = [("OVER", "Dépassement", "Après l'arrivée : dépasse un peu, revient, se pose"), ("BOUNCE", "Rebond", "L'arrivée devient un impact : chute accélérée puis rebonds de plus en plus petits"),
      ("WIND", "Anticipation", "Un petit recul juste avant le départ"), ("STRETCH", "Étirer selon la vitesse", "Clés d'échelle : le calque s'allonge quand il va vite et reprend sa forme à l'arrêt"), ("CLEAN", "Alléger les clés", "Le moins de clés possible pour le même mouvement : après une capture, une simulation, une conversion")]


class AK_OT_spring(bench.Op, bpy.types.Operator):
    "Aides de clés"
    bl_idname = "nemo_kit.spring"
    bl_label = "Aides de clés"
    do: EnumProperty(items=DO)

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description + ". Agit sur les clés choisies, sinon sur la dernière arrivée de chaque propriété" * (p.do in {"OVER", "BOUNCE", "WIND"})

    def execute(self, context):
        s, do = context.scene, self.do
        q, L = s.ak_spring, bench.picked(context, True)
        if not L:
            return self.no("Sélectionner d'abord un calque animé")
        if do == "STRETCH":
            R = {o.name: lengthen(o, s, q) for o in L}
            bad = [f"{n} : {w}" for n, w in R.items() if w]
            if len(bad) == len(R):
                return self.no("Rien à étirer. " + " ; ".join(bad[:3]))
        elif do == "CLEAN":
            G = groups(context)
            sel = any(k.select_control_point for fc in T().all_curves(L) if not drawings.mine(fc) for k in fc.keyframe_points)
            a = b = 0
            for (o, p), (F, X) in G.items():
                for fc in F:
                    u, v = lighten(fc, p, q.tol, (X[0], X[-1]) if sel else None)
                    a, b = a + u, b + v
            if a == b:
                return self.no("Aucune clé en trop à cet écart")
            self.report({"INFO"}, f"{a} clés → {b}")
        else:
            G, full = _arrivals(context, {"OVER": q.time, "BOUNCE": 2}.get(do, 0)) if do != "WIND" else ([(o, p, F, x) for (o, p), (F, X) in groups(context).items() for x in X], 0)
            n = 0
            for o, p, F, x in G:
                if do == "WIND":
                    n += any([windup(fc, x, q) for fc in F])
                    continue
                if do == "BOUNCE":
                    a = min((k[0].co.x for fc in F if (k := _near(fc, x))[0]), default=x)
                    c = min((k[2].co.x for fc in F if (k := _near(fc, x))[2]), default=1e9)
                    if x + hops_time(x - a, q) > c + .01:
                        full += 1
                        continue
                for fc in F:
                    overshoot(fc, x, q) if do == "OVER" else bounce(fc, x, q)
                n += 1
            if not n:
                return self.no("Pas assez de place après cette clé : une autre clé arrive trop tôt" if full else "Sélectionner la clé d'arrivée d'un mouvement" if do != "WIND" else "Sélectionner la clé d'arrivée d'un mouvement, avec de la place avant le départ")
            if full:
                self.report({"INFO"}, f"{full} arrivée(s) laissée(s) : pas assez de place avant la clé suivante")
        s.frame_set(s.frame_current)
        bench.redraw()
        return {"FINISHED"}


class Pane(bench.Pane):
    bl_label = "Aides de clés"

    def draw(self, context):
        l, q = self.layout, context.scene.ak_spring
        for do, props in (("OVER", ("amount", "swings", "time")), ("BOUNCE", ("bounce", "hops")), ("WIND", ("wind", "before")), ("STRETCH", ("stretch",)), ("CLEAN", ("tol",))):
            c = l.column(align=True)
            c.operator("nemo_kit.spring", text=next(d[1] for d in DO if d[0] == do)).do = do
            r = c.row(align=True)
            for p in props:
                r.prop(q, p, text={"amount": "%", "swings": "Fois", "time": "Im.", "bounce": "%", "hops": "Fois", "wind": "%", "before": "Im."}.get(p, None))


FIND = [(n, e, "nemo_kit.spring", {"do": k}, 0) for (k, n, _d), e in zip(DO, ("Overshoot, Excite, elastic, ressort, inertie", "Bounce, Jump, chute", "Anticipation, wind up, recul", "Squash and stretch, écraser étirer, smear", "Key Cleaner, simplify, smoother, lisseur, réduire les clés"))]
classes = (AK_Spring, AK_OT_spring)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_spring = PointerProperty(type=AK_Spring)


def unregister():
    del bpy.types.Scene.ak_spring
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
