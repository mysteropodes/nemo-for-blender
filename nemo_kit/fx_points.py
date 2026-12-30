"""Les points d'effet dans la vue : quatre coins, centre d'un tourbillon ou d'un renflement, contrôle Point. On les tire à la souris, comme dans After."""
import math
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector
from . import coins, courbes, fx, fx_bend, fx_maille, fx_maille_ui, fx_ops, fx_pile, fx_zone_vue
from .comp import PX, size_units
from .fx_cadre import frame
from .gfx import Pen
from .reperes import T, in_comp
from .style import rgb

CORNERS = (("hgx", "hgy", 0, 1), ("hdx", "hdy", 1, 1), ("bdx", "bdy", 1, 0), ("bgx", "bgy", 0, 0))
CENTER = {"shatter", "twirl", "bulge", "rblur", "mirror", "kaleido", "iris", "rramp", "sweep", "flare", "rays", "lens", "ondes", "ripple", "etire", "speed", "stars", "fluide"}
PAIRS = {"degrade": (("dx", "dy"), ("fx", "fy")), **{k: (("ax", "ay"), ("bx", "by")) for k in ("spectrum", "scope")}, "transfo": (("ax", "ay"),), "bend": (("dx", "dy"), ("fx", "fy")), "bolt": (("dx", "dy"), ("fx", "fy"))}      # effets à un ou deux points nommés autrement
_handle, _grab = None, [None]


def points(o):
    """[(numéro d'effet, réglage X, réglage Y, place dans le calque, départ, dans la compo ?)]"""
    out = []
    for i, k, on in fx_pile.stack(o):
        if not on:
            continue
        g = lambda n: o.get(fx_pile.prop(i, n), 0.0)
        if k == "pin":
            x0, y0, x1, y1 = frame(o)
            out += [(i, a, b, Vector((x1 if u else x0, y1 if v else y0, 0)) + Vector((g(a) / PX, -g(b) / PX, 0)), "pin") for a, b, u, v in CORNERS]
        elif k == "bezier":
            x0, y0, x1, y1 = frame(o)
            out += [(i, a + "x", a + "y", Vector((x0 + (x1 - x0) * u + g(a + "x") / PX, y0 + (y1 - y0) * v - g(a + "y") / PX, 0)), "bezier") for a, _n, u, v in fx_bend.EDGES]
        elif k == "maille":
            out += fx_maille_ui.points(o, i)
        elif k in CENTER:
            out.append((i, "x", "y", Vector((g("x") / PX, -g("y") / PX, 0)), "centre"))
        elif k in PAIRS and not (k in {"spectrum", "scope"} and g("ligne") > .5 and o.type in {"CURVE", "FONT"}):
            out += [(i, a, b, Vector((g(a) / PX, -g(b) / PX, 0)), "centre") for a, b in PAIRS[k]]
        elif k == "point":
            w, h = size_units(bpy.context.scene)
            out.append((i, "px", "py", Vector((g("px") / PX - w / 2, h / 2 - g("py") / PX, 0)), "compo"))
    out += fx_zone_vue.points(o)
    s = coins.corner(o) if o.type in {"CURVE", "FONT"} else None
    if s and s[2] or not s and o.type == "CURVE" and coins.angular(o):      # arrondi : la poignée glisse vers le centre
        x0, y0, x1, y1 = frame(o)
        r = min(coins.round_get(o) / PX, min(x1 - x0, y1 - y0) / 2)
        out.append((s[0] if s else 0, "rayon", "rayon", Vector((x0 + r, y1 - r, 0)), "coin"))
    return out


def shown(context):
    try:
        o = context.object
        if context.mode != "OBJECT" or o is None or not o.select_get() or not in_comp(context.scene) or context.scene.ak_2d or not T() or not context.space_data.overlay.show_overlays or context.screen.is_animation_playing:
            return None, []
        from .outil_actif import current
        return (o, points(o)) if ("ak_fx" in o or o.type == "CURVE" and o.get("ak_calque")) and current(context) == "SELECT" else (None, [])
    except (AttributeError, ReferenceError):
        return None, []


def zones(context):
    """Les zones d'effecteur à montrer : celles du calque actif, ou celles que porte le nul actif. [(matrice, rayon, bord doux de 0 à 1, bande ?)]"""
    o, out = context.object, []
    if o is None or not o.select_get() or context.mode != "OBJECT" or not in_comp(context.scene) or not context.space_data.overlay.show_overlays:
        return out
    for x in context.scene.objects if o.type == "EMPTY" else (o,):
        if '"effector"' not in x.get("ak_fx", ""):
            continue
        for i, k, on in fx_pile.stack(x):
            z = x.get(fx_pile.prop(i, "zone")) if k == "effector" and on else None
            if isinstance(z, bpy.types.Object) and (z == o or x == o):
                q = z.matrix_world, x.get(fx_pile.prop(i, "rayon"), 250) / PX, min(1, x.get(fx_pile.prop(i, "bord"), 100) / 100), x.get(fx_pile.prop(i, "genre"), 0) > .5
                if q not in out:
                    out.append(q)
    return out


def rings(c, p, u, dark, blue):
    """Le bord de chaque zone, et en plus clair l'endroit où elle agit à fond"""
    for m, r, soft, band in zones(c):
        far = max(size_units(c.scene)) * 2 / max(m.to_scale().y, 1e-4)
        for k, a in ((r, 1), (r * (1 - soft), .45)):
            if k < r * .02:
                continue
            for L in ([[(s * k, -far), (s * k, far)] for s in (-1, 1)] if band else [[(k * math.cos(t * math.pi / 32), k * math.sin(t * math.pi / 32)) for t in range(65)]]):
                S = [location_3d_to_region_2d(c.region, c.region_data, m @ Vector((*v, 0))) for v in L]
                if all(S):
                    p.line(S, dark[:3] + (.4 * a,), u(2.6))
                    p.line(S, blue[:3] + (a,), u(1.2))


def place(o, q):
    return q[3] if q[4] == "compo" else o.matrix_world @ q[3]


def on_screen(c, o, q):
    """Place à l'écran. La poignée d'arrondi reste un peu à l'intérieur de l'angle, sinon elle serait sous celle du cadre"""
    p = location_3d_to_region_2d(c.region, c.region_data, place(o, q))
    if p is None or q[4] != "coin":
        return p
    x0, y0, x1, y1 = frame(o)
    h = min(x1 - x0, y1 - y0) / 2
    a, m = (location_3d_to_region_2d(c.region, c.region_data, o.matrix_world @ Vector(v)) for v in ((x0, y1, 0), (x0 + h, y1 - h, 0)))      # du coin vers l'intérieur, en diagonale
    if a is None or m is None or (m - a).length < 26 * T().px(1):      # forme trop petite à l'écran
        return None
    least = 22 * T().px(1)
    return p if (p - a).length >= least else a + (m - a).normalized() * least


def hit(context, mx, my):
    o, P = shown(context)
    m, best = Vector((mx, my)), None
    for q in P:
        p = on_screen(context, o, q)
        d = (p - m).length if p else 99
        if d < 10 * T().px(1) and (best is None or d < best[0]):
            best = d, (o, q)
    return best[1] if best and not o.hide_select else None


class AK_OT_fx_point(bpy.types.Operator):
    "Déplacer ce point de l'effet. Maj : un seul axe"
    bl_idname = "nemo_kit.fx_point"
    bl_label = "Déplacer un point d'effet"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        h = hit(context, event.mouse_region_x, event.mouse_region_y) if context.region_data and context.region.type == "WINDOW" else None
        if not h:
            return {"PASS_THROUGH"}
        o, q = h
        self.o, self.i, self.names, self.compo, self.coin = o.name, q[0], q[1:3], q[4] == "compo", q[4] == "coin"
        self.mesh = q[4] == "maille"
        if self.mesh:
            fx_maille_ui.pick(o, q[0], q[2], event.shift)
            T().redraw()
            if event.shift:
                return {"FINISHED"}
            self.start, self.soft = fx_maille.pose(o, q[0]), False
        self.was = [0.0, 0.0] if self.mesh else [coins.round_get(o)] * 2 if self.coin else fx_zone_vue.depart(o, *q[:2]) if q[4] == fx_zone_vue.VUE else [o.get(fx_pile.prop(self.i, n), 0.0) for n in self.names]
        self.keys = {(fc.data_path, fc.array_index): {round(k.co.x, 3) for k in fc.keyframe_points} for fc in T().curves_of(o)}
        self.fx = {n for n, _k, _on in fx_pile.stack(o)}
        self.z = place(o, q)
        self.at = self.local(context, event, o)
        _grab[0] = q[:3]
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def local(self, context, event, o):
        """Point sous la souris, dans le plan du calque"""
        c, a = (event.mouse_region_x, event.mouse_region_y), (context.region, context.region_data)
        p, d = region_2d_to_origin_3d(*a, c), region_2d_to_vector_3d(*a, c)
        if not self.compo:
            m = o.matrix_world.inverted_safe()
            p, d = m @ p, m.to_3x3() @ d
        return p + d * (-p.z / d.z) if abs(d.z) > 1e-6 else p

    def put(self, o, v):
        if self.coin:
            x0, y0, x1, y1 = frame(o)
            coins.round_set(o, max(0, min((v[0] + v[1]) / 2, min(x1 - x0, y1 - y0) / 2 * PX)))
            return
        if self.mesh:
            fx_maille_ui.move(o, self.i, self.start, *v, self.soft)
            return
        if self.names[0] in fx_zone_vue.TAILLES:
            fx_zone_vue.tire(o, self.i, self.names[0], v)
            return
        for n, x in zip(self.names, v):
            q = fx_pile.spec(o, fx_pile.path(self.i, n))[2]
            fx.set_param(o, self.i, q, x)
            fx_ops._key(o, fx_pile.path(self.i, n))

    def back(self, o):
        """Échap : la valeur d'avant, sans la clé ni l'arrondi que le geste a pu poser"""
        self.put(o, self.was)
        for fc in list(T().curves_of(o)):
            p, i, K = fc.data_path, fc.array_index, fc.keyframe_points
            was = self.keys.get((p, i))
            if was is None:
                courbes._drop(o, p, i)
                continue
            for n in reversed([n for n, k in enumerate(K) if round(k.co.x, 3) not in was]):
                K.remove(K[n], fast=True)
            fc.update()
        for n in [n for n, _k, _on in fx_pile.stack(o) if n not in self.fx]:
            fx.save(o, [q for q in fx_pile.stack(o) if q[0] != n])
            fx.drop(o, n)

    def modal(self, context, event):
        o = bpy.data.objects.get(self.o)
        if o is None:
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE":
            d = (self.local(context, event, o) - self.at) * PX
            if event.shift:
                d = Vector((d.x, 0, 0)) if abs(d.x) > abs(d.y) else Vector((0, d.y, 0))
            self.soft = event.alt
            self.put(o, (self.was[0] + d.x, self.was[1] - d.y))
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            _grab[0] = None
            T().redraw()
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self.back(o)
            _grab[0] = None
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class AK_GT_fx_point(bpy.types.Gizmo):
    """Zone sensible, sans dessin"""
    bl_idname = "AK_GT_fx_point"

    def draw(self, context):
        pass

    def test_select(self, context, location):
        try:
            return 0 if hit(context, *location) else -1
        except (ReferenceError, AttributeError):
            return -1


class AK_GGT_fx_point(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_fx_point"
    bl_label = "Points d'effet"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and bool(shown(context)[1])

    @classmethod
    def setup_keymap(cls, keyconfig):
        km = keyconfig.keymaps.new(name="Nemo Kit : points d'effet", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS", any=True)
        return km

    def setup(self, context):
        g = self.gizmos.new("AK_GT_fx_point")
        g.use_tooltip = False
        g.target_set_operator("nemo_kit.fx_point")


def _draw():
    c = bpy.context
    try:
        if c.region_data is None:
            return
        if not T():
            return
        o, P = shown(c)
        p, u, white, dark, blue = Pen(), T().px, rgb("FFFFFF"), rgb("10141C"), rgb("3D6BFF")
        rings(c, p, u, dark, blue)
        if o:
            fx_zone_vue.draw(c, p, o, u, dark, blue)
        S = [(q, on_screen(c, o, q)) for q in P]
        for i in {q[0] for q in P if q[4] == "pin"}:
            L = [s for q, s in S if q[0] == i and s]
            if len(L) == 4:
                p.line(L + L[:1], dark[:3] + (.4,), u(2.4))
                p.line(L + L[:1], blue[:3] + (1,), u(1))
        for i in {q[0] for q in P if q[4] == "bezier"}:
            L = [s for q, s in S if q[0] == i and s]
            if len(L) == 12:
                for k in range(0, 12, 3):               # chaque bord, et ses deux poignées
                    a, b, d, e = L[k], L[k + 1], L[k + 2], L[(k + 3) % 12]
                    B = [a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + d * 3 * t * t * (1 - t) + e * t ** 3 for t in (n / 24 for n in range(25))]
                    p.line(B, dark[:3] + (.4,), u(2.4))
                    p.line(B, blue[:3] + (1,), u(1))
                    for m in ((a, b), (e, d)):
                        p.line(m, white[:3] + (.6,), u(1))
        for i in {q[0] for q in P if q[4] == "maille"}:
            fx_maille_ui.draw(c, p, o, i, u, dark, blue)
        for q, s in S:
            if s is None:
                continue
            if q[4] == "maille":
                fx_maille_ui.dot(p, s, u, q[2] in fx_maille_ui.chosen(o, q[0]), dark)
                continue
            on = _grab[0] == q[:3]
            p.dot(s.x, s.y, u(5.5), dark[:3] + (.55,), white, u(1.4))
            p.dot(s.x, s.y, u(2), blue if on else white)
        p.flush()
    except (ReferenceError, AttributeError):
        pass


classes = (AK_OT_fx_point, AK_GT_fx_point, AK_GGT_fx_point)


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
