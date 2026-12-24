"""Tourner un calque par les coins de son cadre : la souris juste à l'extérieur d'un coin, une flèche courbe s'affiche, et on tire.
Chaque calque tourne autour de son point d'ancrage. Les coins eux-mêmes redimensionnent toujours (cage.py)."""
import math
import bpy
from bpy.props import IntProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import ancre, cadres, cage, fx_points, motion_path, rulers, texte_poignees
from .gfx import Pen, arc, text
from .reperes import ROT, T
from .snap import _Drag, _flat, _lin, tops
from .style import rgb

FAR, EDGE = 30, 7                                       # portée autour du coin, et marge laissée aux côtés, en pixels d'écran
STEP = math.radians(45)                                 # Maj
_live = {}                                              # pendant le geste : la souris et l'angle à écrire
_handle = None


def _u(v):
    return T().px(v) if T() else v


def spots(context):
    """Les quatre coins du cadre à l'écran, dans l'ordre du tour, ou None"""
    mine = cage.ours(context)
    L = mine or cage.others(context)
    if not L:
        return None
    at = cage.rect(L, cadres.box if mine else cage.plain)
    P = [location_3d_to_region_2d(context.region, context.region_data, at(*q)) for q in cage.PARTS[:4]]
    return None if any(p is None for p in P) else P


def corner(P, m, near, far, edge):
    """Rang du coin que la souris frôle par l'extérieur, ou None. P : les coins ; near : la poignée du coin ; edge : la marge des côtés"""
    i = min(range(4), key=lambda k: (P[k] - m).length)
    if not near <= (P[i] - m).length <= far:
        return None
    turn, out = sum(a.cross(b) for a, b in zip(P, P[1:] + P[:1])), -1e9
    for a, b in zip(P, P[1:] + P[:1]):
        s = b - a
        if s.length > 1e-6:
            out = max(out, (m - a).cross(s) / s.length * (1 if turn >= 0 else -1))      # > 0 : dehors, à cette distance du côté
    return i if out > edge else None


def hit(context, mx, my):
    P = spots(context)
    i = corner(P, Vector((mx, my)), _u(11), _u(FAR), _u(EDGE)) if P else None
    if i is None or any(h.hit(context, mx, my) for h in (motion_path, fx_points, rulers)) or texte_poignees.hit(context, mx, my) is not None:
        return None
    return i


def sense(context, o):
    """1 si tourner le calque dans le bon sens le montre ainsi à l'écran, -1 si un parent ou la vue le retourne"""
    p, m = ancre.world(o), _lin(o)
    a, x, y = (_flat(context, location_3d_to_region_2d(context.region, context.region_data, p + v)) for v in (Vector(), m.col[0].normalized() * .1, m.col[1].normalized() * .1))
    return -1 if None not in (a, x, y) and (x - a).cross(y - a) < 0 else 1


class AK_OT_corner_turn(_Drag, bpy.types.Operator):
    "Tourner par ce coin, autour du point d'ancrage. Maj : de 45 en 45 degrés"
    bl_idname = "nemo_kit.corner_turn"
    bl_label = "Tourner"
    part: IntProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        L = tops(cage.ours(context) or cage.others(context))
        if not L:
            return {"CANCELLED"}
        self.L = [(o.name, o.rotation_euler.z, sense(context, o)) for o in L]
        self.last, self.sum = None, 0.0
        # la souris tourne autour de l'ancrage ; à plusieurs calques, autour du milieu du cadre
        return self.begin(context, event, ancre.world(L[0]) if len(L) == 1 else cage.rect(L)(0, 0))

    def aims(self, context):
        return ()                                       # rien à aimanter

    def go(self, context, d, on, shift):
        v, v0 = self.m0 + d - self.p0, self.m0 - self.p0
        a = math.atan2(v.y, v.x)
        w = a - (math.atan2(v0.y, v0.x) if self.last is None else self.last)
        self.sum += (w + math.pi) % (2 * math.pi) - math.pi      # les tours s'ajoutent, comme dans After
        self.last, k = a, self.sum
        if shift:
            _n, r, s = self.L[0]
            k = (round((r + s * k) / STEP) * STEP - r) * s
        for n, r, s in self.L:
            bpy.data.objects[n].rotation_euler.z = r + s * k
        _live.update(at=self.turn.screen(*self.m), deg=bpy.data.objects[self.L[0][0]].ak_r)

    def back(self, context):
        for n, r, _s in self.L:
            bpy.data.objects[n].rotation_euler.z = r

    def done(self, context):
        for n, *_q in self.L:
            if T():
                T().key_if_animated(context, bpy.data.objects[n], ROT, None)

    def end(self, context, r):
        _live.clear()
        return super().end(context, r)


def arrow(p, c, out, u):
    """La flèche courbe à deux pointes, autour du coin c, tournée vers l'extérieur"""
    a = math.degrees(math.atan2(out.y, out.x))
    L = [Vector(q) for q in arc(c.x, c.y, u(17), a - 42, a + 42, 12)]
    for col, w, k in ((rgb("10141C"), u(4.4), u(1.3)), (rgb("FFFFFF"), u(1.8), 0)):
        p.line(L, col, w)
        for tip, back in ((L[0], L[2]), (L[-1], L[-3])):
            d = (tip - back).normalized()
            s = Vector((-d.y, d.x))
            p.tri(tip + d * (u(5) + k), tip - d * (u(1) + k) + s * (u(4) + k), tip - d * (u(1) + k) - s * (u(4) + k), col)


class AK_GT_turn(bpy.types.Gizmo):
    """La zone à l'extérieur d'un coin ; sa flèche ne se montre que souris dessus"""
    bl_idname = "AK_GT_turn"
    __slots__ = ("part",)

    def draw(self, context):
        try:
            P = spots(context) if self.is_highlight and not _live else None
            if P:
                p, c = Pen(), P[self.part]
                out = c - sum(P, Vector((0, 0))) / 4
                arrow(p, c, out if out.length > 1e-6 else Vector((1, 1)), _u)
                p.flush()
        except (AttributeError, ReferenceError):
            pass

    def test_select(self, context, location):
        try:
            return 0 if hit(context, *location) == self.part else -1
        except (AttributeError, ReferenceError):
            return -1


class AK_GGT_corner_turn(bpy.types.GizmoGroup):
    bl_idname, bl_label, bl_space_type, bl_region_type, bl_options = "AK_GGT_corner_turn", "Rotation par les coins", "VIEW_3D", "WINDOW", {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and context.space_data.overlay.show_overlays and bool(cage.ours(context) or cage.others(context))

    @classmethod
    def setup_keymap(cls, keyconfig):                   # un simple clic doit encore choisir un calque
        km = keyconfig.keymaps.new(name="Nemo Kit : rotation par les coins", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "CLICK_DRAG", shift=-1, ctrl=-1, oskey=-1)       # Alt+glisser tourne la vue
        return km

    def setup(self, context):
        for i in range(4):
            g = self.gizmos.new("AK_GT_turn")
            g.part, g.use_tooltip = i, False
            g.target_set_operator("nemo_kit.corner_turn").part = i


def _draw():
    """L'angle, à côté de la souris, pendant qu'on tourne"""
    if _live:
        x, y = _live["at"]
        s, p, u = f"{_live['deg']:.1f}°".replace(".", "," if bpy.app.translations.locale[:2] == "fr" else "."), Pen(), _u
        p.rect(x + u(14), y + u(8), x + u(70), y + u(28), rgb("10141C", .88), u(5))
        p.flush()
        text(x + u(42), y + u(14), s, u(12), rgb("FFFFFF"), center=True)


classes = (AK_OT_corner_turn, AK_GT_turn, AK_GGT_corner_turn)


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
