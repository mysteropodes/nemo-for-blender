"""Geste « Os » de Shapper : poser de vrais os sur une image découpée en maillage, les plier à la souris"""
import math
import bpy
from mathutils import Vector
from . import maille_butee, maille_calque as mc, pen, rig_choix
from .comp import PX
from .gfx import Pen
from .reperes import T, in_comp
from .rig_choix import unit
from .rig_prise import active, state as pins
from .style import rgb
from .tirer import Pull

state = {"start": None, "next": False}                  # départ d'une chaîne (unités du calque) ; le prochain clic prolonge l'os choisi
dessous = []                                            # f(contexte, armature, os choisi, pinceau, couleur) : dessinés avant les os
_handle = None


def on(context):
    return context.window_manager.ak_rig_mode == "BONE" and active(context)


def layer(context):
    """L'image dont on règle les os : le calque choisi, ou celui que portent les os choisis"""
    o = context.object
    if o is None or not o.select_get():
        return None
    if o.type == "ARMATURE" and o.parent and mc.armature(o.parent) == o:
        return o.parent
    return o if mc.able(o) else None


def chosen(x):
    b = x.data.bones.active if x else None
    return x.pose.bones.get(b.name) if b else None


def ends(context, x, p):
    """Le début et le bout d'un os, à l'écran"""
    r, r3 = context.region, context.region_data
    return pen.screen(r, r3, x, p.head), pen.screen(r, r3, x, p.tail)


def grab(context, x, mx, my):
    """(os sous la souris, True si c'est son bout)"""
    m, best = Vector((mx, my)), (unit(9), None, False)
    for p in x.pose.bones if x else ():
        a, b = ends(context, x, p)
        if (b - m).length < unit(11):
            return p, True
        d = b - a
        t = max(0, min(1, (m - a).dot(d) / max(d.length_squared, 1e-6)))
        far = (a + d * t - m).length
        if far < best[0]:
            best = far, p, False
    return best[1:]


def path(p):
    return f'pose.bones["{bpy.utils.escape_identifier(p.name)}"].rotation_euler'


def rest(p, v):
    """Un point vu sur l'os plié → sa place quand l'os est au repos"""
    return p.bone.matrix_local @ p.matrix.inverted() @ v


def add(context, o, v):
    """Un os de plus, de la dernière articulation au point v du calque (unités). Renvoie l'os, ou None si ce clic pose le départ"""
    if mc.PLAN not in o:
        if mc.rebuild(o):
            return None
    x, f = mc.armature(o), mc.Frame(o)
    up = chosen(x) if state["next"] else None
    if up is None and state["start"] is None:
        state["start"] = tuple(v[:2])
        return None
    if up:
        w = x.matrix_local @ rest(up, x.matrix_local.inverted() @ v)
        chain = [(up.name, None, f.px([w[:2]])[0])]
    else:
        chain = [(-1, *f.px([state["start"], v[:2]]))]
    p = mc.add_bones(context, o, chain)[0]
    x = mc.armature(o)
    x.data.bones.active = p.bone
    p.keyframe_insert("rotation_euler", index=2, frame=context.scene.frame_current)
    state["start"], state["next"] = None, True
    return p


def typed(context, k):
    """Touches et boutons communs avec les pins : Entrée commence une autre chaîne, Effacer retire l'os choisi"""
    o = layer(context)
    x = mc.armature(o) if o else None
    p = chosen(x)
    if k == "CHAIN":
        state["start"], state["next"] = None, False
        if x:
            x.data.bones.active = None
    elif k == "DROP" and p:
        mc.drop_bone(context, o, p.name)
        state["next"] = False
    elif k == "REST" and x:
        for q in x.pose.bones:
            q.rotation_euler.z = 0
            T().key_if_animated(context, x, path(q), 2)
    elif k == "KEYS" and x:
        for q in x.pose.bones:
            q.keyframe_insert("rotation_euler", index=2, frame=context.scene.frame_current)
    else:
        return {"PASS_THROUGH"}
    if T():
        T().redraw()
    return {"FINISHED"}


class AK_OT_maille_os(Pull, bpy.types.Operator):
    "Shapper : poser des os et les plier"
    bl_idname = "nemo_kit.maille_os"
    bl_label = "Os"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if not on(context) or context.region_data is None or context.region.type != "WINDOW":
            return {"PASS_THROUGH"}
        o = layer(context)
        if o is None:
            from . import outil_actif, tools, vue_prise
            u = tools.under(context, vue_prise.on_plane(context, event.mouse_region_x, event.mouse_region_y), ("MESH",))
            if not mc.able(u):
                self.report({"INFO"}, "Les os se posent sur une image avec de la transparence")
                return {"CANCELLED"}
            outil_actif.focus(context, u)
            return {"FINISHED"}
        self.o, self.x, self.y, self.moved = o, event.mouse_region_x, event.mouse_region_y, False
        x = self.rig = mc.armature(o)
        self.p, tip = grab(context, x, self.x, self.y)
        if self.p is None:
            add(context, o, pen.local(context, o, self.x, self.y))
            context.area.tag_redraw()
            return {"FINISHED"}
        x.data.bones.active = self.p.bone
        state["start"], state["next"] = None, tip       # cliquer un bout : le prochain clic le prolonge
        self.old = self.p.rotation_euler.z
        self.from_ = self.angle(context, self.x, self.y)
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def angle(self, context, mx, my):
        d = pen.local(context, self.rig, mx, my) - self.p.head
        return math.atan2(d.y, d.x)

    def seen(self, here):
        pins["mouse"] = here

    def pull(self, context, event, x, y):
        a = (self.angle(context, x, y) - self.from_ + math.pi) % math.tau - math.pi
        if event.shift:
            a = round(a / math.radians(15)) * math.radians(15)
        self.p.rotation_euler.z = maille_butee.tient(self.p, self.old + a)
        state["next"] = False

    def drop(self, context):
        if self.moved:
            T().key_if_animated(context, self.rig, path(self.p), 2)

    def undo(self, context):
        self.p.rotation_euler.z = self.old


def _draw():
    c = bpy.context
    if c.region_data is None or not in_comp(c.scene) or not on(c) or c.screen.is_animation_playing:
        return
    o = layer(c)
    if o is None:
        return
    x, p, u, blue, white, dark = mc.armature(o), Pen(), unit, rgb("4F8CFF"), rgb("FFFFFF"), rgb("10141C")
    now = chosen(x)
    for f in dessous if now else ():
        f(c, x, now, p, blue)
    for q in x.pose.bones if x else ():
        a, b = ends(c, x, q)
        d, col = b - a, white if q == now else blue
        if d.length > 1:
            n, e = Vector((-d.y, d.x)).normalized() * u(6), a + d * .18
            p.tri(a, e + n, e - n, col[:3] + (.6,))
            p.tri(e + n, b, e - n, col[:3] + (.4,))
            p.line([a, e + n, b, e - n], dark, u(1), closed=True)
        for v, r in ((a, 4), (b, 5.5)):
            p.dot(v.x, v.y, u(r), col, dark, u(1.4))
    m, s = pins["mouse"], state["start"]                # la souris est suivie pour tous les gestes de Shapper
    a = ends(c, x, now)[1] if now and state["next"] else rig_choix.at(c, o, (s[0] * PX, s[1] * PX)) if s else None
    if a is not None:
        if m:
            p.line([a, Vector(m)], white[:3] + (.5,), u(1.2))
        p.dot(a.x, a.y, u(5.5), blue, white, u(1.6))
    p.flush()


def register():
    global _handle
    bpy.utils.register_class(AK_OT_maille_os)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    bpy.utils.unregister_class(AK_OT_maille_os)
