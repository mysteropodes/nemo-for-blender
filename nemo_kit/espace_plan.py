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
WHEEL = 41                                              # rayon des anneaux à l'écran, en pixels : espace_ui les dessine à cette taille
_live, _handle = {}, None
spot = {"at": (0, 0, 0)}                                # où sont les poignées, dans le monde : espace_ui le dit à chaque dessin


def toward(r3, p):
    """La direction qui va de ce point vers l'œil"""
    v = r3.view_matrix.inverted()
    return ((v.translation - p) if r3.is_perspective else v.col[2].xyz).normalized()


def turned(context, p, axis, a, b, wheel):
    """De combien le plan tourne quand la souris va de a à b, sur l'anneau posé en p : en suivant l'anneau, ou, s'il se voit par la tranche, en le faisant rouler comme une molette"""
    r3, eye = context.region_data, toward(context.region_data, p)
    if abs(axis @ eye) > .3:
        flat = Matrix.Translation(p) @ axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
        u, v = (espace.meet(flat, *espace.ray(context, *q)) for q in (a, b))
        if u is None or v is None or min((u - p).length, (v - p).length) < 1e-6:
            return 0.0
        u, v = u - p, v - p
        return math.atan2(u.cross(v) @ axis, u @ v)
    way = r3.view_matrix.to_3x3() @ axis.cross(eye)     # le bord de la molette le plus proche de l'œil part de ce côté
    return (b - a) @ Vector((way.x, way.y)).normalized() / wheel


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
    part: EnumProperty(items=[("X", "Basculer", ""), ("Y", "Pivoter", ""), ("Z", "Pousser", "")], options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and in_comp(context.scene) and espace.active(context)

    def invoke(self, context, event):
        e = context.scene.ak_espace
        self.m, self.at, self.old, self.sum = espace.plane(context), Vector(spot["at"]), (tuple(e.loc), tuple(e.rot)), 0.0
        self.last = Vector((event.mouse_region_x, event.mouse_region_y))
        self.wheel = WHEEL * T().ui_scale()
        context.workspace.status_text_set("Glisser : le plan suit    Maj : pas de 15°    Échap : annuler")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def go(self, context, now, even):
        e, m, i = context.scene.ak_espace, self.m, "XYZ".index(self.part)
        p, axis = self.at, m.col[i].xyz
        if self.part == "Z":
            self.sum += pushed(context, p, axis, self.last, now)
            e.loc = m.translation + axis * self.sum
            word = f"{self.sum * espace.PX:+.0f} px"
        else:
            self.sum += turned(context, p, axis, self.last, now, self.wheel)
            a = round(self.sum / STEP) * STEP if even else self.sum
            e.rot = (m.to_3x3() @ Matrix.Rotation(a, 3, self.part)).to_euler()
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
    if _live:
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
