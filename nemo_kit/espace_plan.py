"""Tirer les poignées du plan de dessin : la grille suit la main en direct, d'un mouvement régulier quel que soit l'angle de vue.
Tout se mesure depuis la place du plan au début du geste : une poignée qui bouge avec le plan ne peut pas fausser l'angle."""
import math
import bpy
from bpy.props import EnumProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Matrix, Vector
from . import espace
from .gfx import Pen, text
from .reperes import T, in_comp
from .style import rgb

STEP = math.radians(15)                                 # Maj : l'angle avance par pas
_live, _handle = {}, None
SIDES = {"L": (-1, 0), "R": (1, 0), "B": (0, -1), "T": (0, 1)}       # les quatre bords du plan
spot = {"at": (0, 0, 0), "far": 1.0}                    # la flèche, dans le monde, et la distance du centre aux bords : espace_ui le dit à chaque dessin


def busy():
    """Une poignée est-elle tenue ?"""
    return bool(_live)


def held():
    """Le bord tenu, ou rien"""
    return _live.get("part", "")


def toward(r3, p):
    """La direction qui va de ce point vers l'œil"""
    v = r3.view_matrix.inverted()
    return ((v.translation - p) if r3.is_perspective else v.col[2].xyz).normalized()


def hinge(m, side, far):
    """Le bord tiré → (axe du plan autour duquel il tourne, bras du centre au bord, dans le monde)"""
    x, y = SIDES[side]
    return "Y" if x else "X", m.to_3x3() @ Vector((x * far, y * far, 0))


def rate(context, m, part, arm):
    """Ce qu'un pixel de souris fait tourner, en radians, dans chaque direction de l'écran. Le bord suit la main ; vu de face il n'a nulle part où aller, alors le pousser vers le centre l'éloigne"""
    r, r3, c = context.region, context.region_data, m.translation
    unit, way = espace.size_at(context, c), m.col["XYZ".index(part)].xyz.normalized().cross(arm)
    p, o = location_3d_to_region_2d(r, r3, c + arm), location_3d_to_region_2d(r, r3, c)
    q = location_3d_to_region_2d(r, r3, c + arm + way * .02)
    full = arm.length / unit
    t = (q - p) / .02 if p and q else Vector((0, 0))
    if t.length > .4 * full:
        return t / t.length_squared
    inward = (o - p) if p and o else Vector((0, 0))
    if inward.length < .2 * full:
        return Vector((0, 0))
    return inward.normalized() / full * (-1 if way @ toward(r3, c) > 0 else 1)


def pushed(context, p, n, a, b):
    """De combien le plan avance : le long de sa flèche, ou, quand elle pointe vers l'œil, la souris qui monte l'éloigne"""
    r, r3, unit = context.region, context.region_data, espace.size_at(context, p)
    n0, n1 = location_3d_to_region_2d(r, r3, p), location_3d_to_region_2d(r, r3, p + n * unit * 40)
    d = (n1 - n0) / 40 if n0 and n1 else Vector((0, 0))
    if d.length > .25:
        return (b - a) @ d / d.length_squared * unit
    return -(b - a).y * unit * math.copysign(1, n @ toward(r3, p))


class AK_OT_plan_tire(bpy.types.Operator):
    "Glisser : le plan de dessin suit. Maj : de 15 en 15 degrés"
    bl_idname = "nemo_kit.plan_tire"
    bl_label = "Bouger le plan de dessin"
    bl_options = {"UNDO", "INTERNAL"}
    part: EnumProperty(items=[*((k, "Incliner", "") for k in SIDES), ("Z", "Pousser", "")], options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and in_comp(context.scene) and espace.active(context)

    def invoke(self, context, event):
        e = context.scene.ak_espace
        self.m, self.at, self.old, self.sum = espace.plane(context), Vector(spot["at"]), (tuple(e.loc), tuple(e.rot)), 0.0
        self.last = Vector((event.mouse_region_x, event.mouse_region_y))
        if self.part != "Z":
            self.axis, arm = hinge(self.m, self.part, spot["far"])
            self.rate = rate(context, self.m, self.axis, arm)
        _live.update(at=tuple(self.last), word="", part=self.part)
        context.workspace.status_text_set("Glisser : le plan suit    Maj : pas de 15°    Échap : annuler")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def go(self, context, now, even):
        e, m = context.scene.ak_espace, self.m
        if self.part == "Z":
            axis = m.col[2].xyz
            self.sum += pushed(context, self.at, axis, self.last, now)
            e.loc = m.translation + axis * self.sum
            word = f"{self.sum * espace.PX:+.0f} px"
        else:
            self.sum += (now - self.last) @ self.rate
            a = round(self.sum / STEP) * STEP if even else self.sum
            e.rot = (m.to_3x3() @ Matrix.Rotation(a, 3, self.axis)).to_euler()
            word = f"{math.degrees(a):+.0f}°"
        self.last = now
        _live.update(at=tuple(now), word=word)

    def modal(self, context, event):
        stop = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"
        if event.type == "MOUSEMOVE" or event.type in {"LEFT_SHIFT", "RIGHT_SHIFT"}:
            self.go(context, Vector((event.mouse_region_x, event.mouse_region_y)), event.shift)
        elif stop:
            context.scene.ak_espace.loc, context.scene.ak_espace.rot = self.old
        done = stop or event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if done:
            _live.clear()
            context.workspace.status_text_set(None)
        context.area.tag_redraw()                       # la grille avec la poignée, pas seulement au relâcher
        return {"CANCELLED"} if stop else {"FINISHED"} if done else {"RUNNING_MODAL"}


def _draw():
    """La valeur, à côté de la souris, pendant qu'on tire"""
    if _live.get("word"):
        (x, y), p, u = _live["at"], Pen(), T().px
        p.rect(x + u(14), y + u(8), x + u(78), y + u(28), rgb("10141C", .88), u(5))
        p.flush()
        text(x + u(46), y + u(14), _live["word"], u(12), rgb("FFFFFF"), center=True)


def register():
    global _handle
    bpy.utils.register_class(AK_OT_plan_tire)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    bpy.utils.unregister_class(AK_OT_plan_tire)
