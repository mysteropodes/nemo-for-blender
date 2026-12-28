"""Copies en grille, en ligne, en cercle ou le long d'un tracé, avec un décalage progressif de rotation, d'échelle, d'opacité et de temps.
Chaque copie est un vrai calque, libre d'être retouché seul. Les mêmes réglages rangent aussi des calques qui existent déjà."""
import math
import random
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty
from . import ancre, bench, cadres, expr_notes, follow
from .comp import PX
from .reperes import OPA, ROT, T

MAX = 400
MODES = [("GRID", "Grille", "Colonnes et rangées, centrées sur le calque"), ("LINE", "Ligne", "Chaque copie décalée de la précédente, à partir du calque"), ("RING", "Cercle", "Réparties sur un cercle centré sur le calque"), ("PATH", "Tracé", "Réparties le long d'une forme")]


class AK_Copies(bpy.types.PropertyGroup):
    mode: EnumProperty(name="Disposition", items=MODES)
    n: IntProperty(name="Nombre", description="Nombre total de calques, celui de départ compris", default=6, min=2, max=MAX)
    cols: IntProperty(name="Colonnes", default=4, min=1, max=100)
    rows: IntProperty(name="Rangées", default=3, min=1, max=100)
    gap: BoolProperty(name="Entre les bords", default=True, description="Le pas compte l'espace laissé entre deux calques. Sinon, il compte de centre à centre")
    dx: FloatProperty(name="Pas X", description="En pixels", default=20, precision=1, step=100)
    dy: FloatProperty(name="Pas Y", description="En pixels", default=20, precision=1, step=100)
    brick: BoolProperty(name="En quinconce", description="Une rangée sur deux est décalée d'un demi-pas")
    radius: FloatProperty(name="Rayon", description="En pixels", default=250, min=0, precision=1, step=100)
    start: FloatProperty(name="Départ", description="Angle du premier calque, en degrés : 0 en haut", default=0, precision=1, step=100)
    arc: FloatProperty(name="Étendue", description="Partie du cercle occupée, en degrés", default=360, min=-360, max=360, precision=1, step=100)
    turn: BoolProperty(name="Orienter", description="Chaque calque tourne avec le cercle ou le tracé", default=True)
    path: PointerProperty(name="Tracé", type=bpy.types.Object, poll=lambda _s, o: o.type == "CURVE" and o.get("ak_calque") and o.name in bpy.context.scene.objects)
    rot: FloatProperty(name="Rotation", description="Degrés ajoutés à chaque copie", default=0, precision=1, step=100)
    scale: FloatProperty(name="Échelle", description="Échelle de la dernière copie, en % du calque de départ", default=100, min=0, soft_max=300, precision=0, step=100)
    opacity: FloatProperty(name="Opacité", description="Opacité de la dernière copie, en % du calque de départ", default=100, min=0, max=100, precision=0, step=100)
    time: FloatProperty(name="Temps", description="Images de décalage entre deux copies : la barre et toutes les clés", default=0, precision=0, step=100)
    order: EnumProperty(name="Ordre", items=[("ROW", "Dans l'ordre", ""), ("CENTER", "Du centre", "Le décalage part du milieu"), ("RANDOM", "Au hasard", "")], description="Ordre du décalage progressif")


# ---------------------------------------------------------------- les places
def _walk(x, n):
    """n places à distance égale le long de la forme : [(point, tangente)] dans la compo"""
    P = [x.matrix_world @ p for L in follow.pieces(x) for p in L]
    P = [p for i, p in enumerate(P) if not i or (p - P[i - 1]).length > 1e-7]
    if len(P) < 2:
        return []
    D = [0.0]
    for a, b in zip(P, P[1:]):
        D.append(D[-1] + (b - a).length)
    ring, out, k = x.data.splines[0].use_cyclic_u, [], 1
    for i in range(n):
        d = D[-1] * i / (n if ring else max(1, n - 1))
        while k < len(D) - 1 and D[k] < d:
            k += 1
        a, b = P[k - 1], P[k]
        out.append((a.lerp(b, (d - D[k - 1]) / (D[k] - D[k - 1])), b - a))
    return out


def spots(q, n, home, size):
    """[(x, y, rotation en degrés)] en unités, dans la compo. home : le milieu de l'ensemble (ou le premier, en ligne)"""
    w, h = size if q.gap else (0.0, 0.0)
    sx, sy = w + q.dx / PX, h + q.dy / PX
    if q.mode == "LINE":
        sx, sy = (q.dx / PX + w * (q.dx != 0) * math.copysign(1, q.dx)) if q.gap else q.dx / PX, (q.dy / PX + h * (q.dy != 0) * math.copysign(1, q.dy)) if q.gap else q.dy / PX
        return [(home[0] + i * sx, home[1] - i * sy, 0.0) for i in range(n)]
    if q.mode == "GRID":
        rows = math.ceil(n / q.cols)
        half = .25 if q.brick and rows > 1 else 0
        return [(home[0] + (i % q.cols - (q.cols - 1) / 2 + (half if i // q.cols % 2 else -half)) * sx, home[1] - (i // q.cols - (rows - 1) / 2) * sy, 0.0) for i in range(n)]
    if q.mode == "RING":
        step = q.arc / (n if abs(abs(q.arc) - 360) < .01 else max(1, n - 1))
        A = [q.start + i * step for i in range(n)]
        return [(home[0] + q.radius / PX * math.sin(math.radians(a)), home[1] + q.radius / PX * math.cos(math.radians(a)), -a if q.turn else 0.0) for a in A]
    return [(p.x, p.y, math.degrees(math.atan2(d.y, d.x)) if q.turn else 0.0) for p, d in _walk(q.path, n)] if q.path else []


def ranks(q, n):
    """Avancement de chaque calque dans le décalage progressif, en pas"""
    if q.mode == "GRID" and q.order == "CENTER":
        rows = math.ceil(n / q.cols)
        D = [math.hypot(i % q.cols - (q.cols - 1) / 2, i // q.cols - (rows - 1) / 2) for i in range(n)]
        return [d - min(D) for d in D]
    if q.order == "CENTER":
        return [abs(i - (n - 1) / 2) - (0 if n % 2 else .5) for i in range(n)]
    R = list(range(n))
    if q.order == "RANDOM":
        random.Random(n * 7919).shuffle(R)
    return R


def nudge(o, path, i, f):
    """Applique f à la valeur et à toutes ses clés"""
    if expr_notes.on(o, path):
        return
    if path == OPA:
        T().prepare_opacity(o)
    for fc in T().curves_for(o, path):
        if i is None or fc.array_index == i:
            for k in fc.keyframe_points:
                for h in ("handle_left", "co", "handle_right"):
                    getattr(k, h).y = f(getattr(k, h).y)
            fc.update()
    if i is None:
        o[path[2:-2]] = f(o[path[2:-2]])
    else:
        v = getattr(o, path)
        v[i] = f(v[i])


def dress(q, L, S, spin=True):
    """Met chaque calque de L à sa place, puis décale rotation, échelle, opacité et temps"""
    R = ranks(q, len(L))
    top = max(R) or 1
    for o, (x, y, a), r in zip(L, S, R):
        c = ancre.world(o)
        bench.shift(o, (x - c.x, y - c.y))
        a += q.rot * r if spin else 0
        if a and (spin or q.turn):
            nudge(o, ROT, 2, lambda v: v + math.radians(a))
        if spin:
            k = 1 + (q.scale / 100 - 1) * r / top
            if k != 1:
                for i in (0, 1):
                    nudge(o, "scale", i, lambda v: v * k)
            m = 1 + (q.opacity / 100 - 1) * r / top
            if m != 1:
                nudge(o, OPA, None, lambda v: v * m)
        if q.time and r:
            T().move_span(o, round(q.time * r), True)


def count(q, n=None):
    return q.cols * q.rows if q.mode == "GRID" else q.n


class AK_OT_copies(bench.Op, bpy.types.Operator):
    "Copier les calques sélectionnés selon cette disposition"
    bl_idname = "nemo_kit.copies"
    bl_label = "Copier en grille, en cercle…"

    def execute(self, context):
        q, t, L = context.scene.ak_copies, T(), bench.picked(context)
        if not L:
            return self.no("Sélectionner d'abord le calque à copier")
        if q.mode == "PATH" and (q.path is None or q.path in L or not follow.pieces(q.path)):
            return self.no("Choisir la forme à suivre dans « Tracé »")
        n = count(q)
        if n * len(L) > MAX:
            return self.no(f"{n * len(L)} calques : pas plus de {MAX} d'un coup")
        made = []
        for o in L:
            w = bench.size(o)
            home = ancre.world(o)
            G = [o]
            while len(G) < n:                           # double le nombre à chaque tour : 100 copies en 7 fois
                t.pick(context, G[:n - len(G)])
                bpy.ops.nemo_kit.duplicate("EXEC_DEFAULT", calque=True)
                G += t.picked_layers(context)
            context.view_layer.update()
            for i, x in enumerate(G[1:], 2):
                x.name = f"{o.name} {i}"
            dress(q, G, spots(q, n, home, w))
            made += G
        t.pick(context, made)
        bench.redraw()
        self.report({"INFO"}, f"{len(made)} calques, celui de départ compris")
        return {"FINISHED"}


class AK_OT_lay_out(bench.Op, bpy.types.Operator):
    "Ranger les calques sélectionnés selon cette disposition, dans l'ordre de la timeline. Rotation, échelle et opacité ne changent pas, sauf l'orientation sur un cercle ou un tracé"
    bl_idname = "nemo_kit.lay_out"
    bl_label = "Ranger en grille, en cercle…"

    def execute(self, context):
        q, L = context.scene.ak_copies, bench.picked(context, True)
        L = [o for o in L if not (q.mode == "PATH" and o == q.path)]
        if len(L) < 2:
            return self.no("Sélectionner au moins deux calques")
        C = [cadres.center(o) for o in L]
        W = [bench.size(o) for o in L]
        home = C[0] if q.mode == "LINE" else sum(C[1:], C[0].copy()) / len(C)
        S = spots(q, len(L), home, (max(w for w, _h in W), max(h for _w, h in W)))
        if not S:
            return self.no("Choisir la forme à suivre dans « Tracé »")
        S = [(x + ancre.world(o).x - c.x, y + ancre.world(o).y - c.y, a) for (x, y, a), o, c in zip(S, L, C)]      # c'est le milieu qui va à la place
        dress(q, L, S, spin=False)
        bench.redraw()
        return {"FINISHED"}


class Pane(bench.Pane):
    bl_label = "Copies et rangement"

    def draw(self, context):
        l, q = self.layout, context.scene.ak_copies
        l.row(align=True).prop(q, "mode", expand=True)
        c = bench.split(l)
        if q.mode == "GRID":
            c.prop(q, "cols")
            c.prop(q, "rows")
        else:
            c.prop(q, "n")
        if q.mode in {"GRID", "LINE"}:
            c.prop(q, "dx")
            c.prop(q, "dy")
            c.prop(q, "gap")
            if q.mode == "GRID":
                c.prop(q, "brick")
        elif q.mode == "RING":
            for k in ("radius", "start", "arc", "turn"):
                c.prop(q, k)
        else:
            c.prop(q, "path")
            c.prop(q, "turn")
        c = bench.split(l)
        c.label(text="D'une copie à l'autre")
        for k in ("rot", "scale", "opacity", "time"):
            c.prop(q, k)
        if q.time or q.rot or q.scale != 100 or q.opacity != 100:
            c.prop(q, "order")
        r = l.row(align=True)
        r.scale_y = 1.25
        r.operator("nemo_kit.copies", text="Copier", icon="DUPLICATE")
        r.operator("nemo_kit.lay_out", text="Ranger la sélection", icon="GRID")


FIND = [("Copier en grille, en cercle, le long d'un tracé", "Repeater, Duplicate grid, radial, Layer Repeater, clones, répéter le calque", "nemo_kit.copies", {}, 0),
        ("Ranger les calques en grille ou en cercle", "Arrange, Distribute grid, circle, disposer, répartir", "nemo_kit.lay_out", {}, 0)]
classes = (AK_Copies, AK_OT_copies, AK_OT_lay_out)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_copies = PointerProperty(type=AK_Copies)


def unregister():
    del bpy.types.Scene.ak_copies
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
