"""Caler la pelure : déplacer ou tourner les dessins voisins, à l'écran seulement, pour les poser sous celui qu'on fait. C'est le papier qu'on décale sur la table lumineuse :
un personnage qui a avancé de trois pas revient sous la main, et son dessin reste où il est"""
import math
import bpy
from bpy.props import BoolProperty, FloatProperty, FloatVectorProperty
from mathutils import Matrix, Vector
from . import pelure_volet
from .comp import PX
from .reperes import T, in_comp


def moved(s):
    return any(abs(v) > 1e-4 for v in (*s.ak_calage, s.ak_calage_angle))


def matrix(s, o, side):
    """Où se dessine un fantôme de ce calque : sa place, décalée. side : "IN", un dessin d'avant ; "OUT", un d'après"""
    m = o.matrix_world
    if not moved(s) or side == "OUT" and not s.ak_calage_apres:
        return m
    k = -1 if side == "OUT" and s.ak_calage_miroir else 1                 # le dessin d'après, décalé dans l'autre sens
    c = Vector((*m.translation.xy, 0))
    return Matrix.Translation((k * s.ak_calage[0] / PX, -k * s.ak_calage[1] / PX, 0)) @ Matrix.Translation(c) @ Matrix.Rotation(-k * s.ak_calage_angle, 4, "Z") @ Matrix.Translation(-c) @ m


def _changed(s, context):
    if moved(s) and not s.ak_onion_line and not s.ak_onion_hand:           # la pelure de Blender ne se décale pas : le kit dessine la sienne, aux mêmes opacités
        pelure_volet.write(s, "IN", pelure_volet.bars(s, "IN"), pelure_volet.count(s, "IN"))
    pelure_volet.redraw(context)


class AK_OT_pelure_calage(bpy.types.Operator):
    "Tirer les dessins voisins dans la vue pour les caler sous le dessin du moment. Maj : tourner. Entrée ou clic : garder ; Échap : annuler"
    bl_idname, bl_label, bl_options = "nemo_kit.pelure_calage", "Caler les dessins voisins", {"UNDO", "INTERNAL"}
    zero: BoolProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.scene.ak_2d

    def execute(self, context):
        context.scene.ak_calage, context.scene.ak_calage_angle = (0, 0), 0
        return {"FINISHED"}

    def invoke(self, context, event):
        if self.zero:
            return self.execute(context)
        a = next((q for q in context.screen.areas if q.type == "VIEW_3D"), None)
        if a is None:
            return {"CANCELLED"}
        s = context.scene
        self.mode = pelure_volet.etat(s)
        s.ak_onion = True
        self.region, self.r3 = next(r for r in a.regions if r.type == "WINDOW"), a.spaces.active.region_3d
        self.was, self.at = (tuple(s.ak_calage), s.ak_calage_angle), None
        context.window.cursor_set("SCROLL_XY")
        context.workspace.status_text_set("Tirer : déplacer les dessins voisins    Maj : tourner    Clic ou Entrée : garder    Échap : annuler")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def spot(self, event):
        from bpy_extras.view3d_utils import region_2d_to_location_3d as to
        return to(self.region, self.r3, (event.mouse_x - self.region.x, event.mouse_y - self.region.y), (0, 0, 0))

    def modal(self, context, event):
        s = context.scene
        if event.type == "MOUSEMOVE":
            p = self.spot(event)
            if self.at is not None:
                d = p - self.at
                if event.shift:
                    s.ak_calage_angle += d.x * math.radians(12)
                else:
                    s.ak_calage = s.ak_calage[0] + d.x * PX, s.ak_calage[1] - d.y * PX
            self.at = p
        elif event.type in {"LEFTMOUSE", "RET", "NUMPAD_ENTER"} and event.value == "PRESS":
            return self.end(context, {"FINISHED"})
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            s.ak_calage, s.ak_calage_angle = self.was
            pelure_volet.rend(s, self.mode)
            return self.end(context, {"CANCELLED"})
        elif event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM"}:
            return {"PASS_THROUGH"}
        return {"RUNNING_MODAL"}

    def end(self, context, r):
        context.window.cursor_set("DEFAULT")
        context.workspace.status_text_set(None)
        return r


def settings(l, s):
    """Sous les réglages de la pelure"""
    r = l.row(align=True)
    r.operator("nemo_kit.pelure_calage", text="Caler dans la vue", icon="VIEW_PAN")
    if moved(s):
        r.operator("nemo_kit.pelure_calage", text="", icon="LOOP_BACK").zero = True
        r = l.row(align=True)
        r.prop(s, "ak_calage", text="")
        r.prop(s, "ak_calage_angle", text="")
        c = l.column(align=True)
        c.prop(s, "ak_calage_apres")
        q = c.column(align=True)
        q.active = s.ak_calage_apres
        q.prop(s, "ak_calage_miroir")


FIND = [("Caler la pelure d'oignon dans la vue", "Shift and trace, onion skin offset, peg bar, décaler les fantômes, calage, réglette", "nemo_kit.pelure_calage", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_pelure_calage)
    S = bpy.types.Scene
    S.ak_calage = FloatVectorProperty(name="Décalage des dessins voisins", description="En pixels, à l'écran seulement", size=2, precision=0, step=100, update=_changed)
    S.ak_calage_angle = FloatProperty(name="Rotation des dessins voisins", description="À l'écran seulement, autour du calque", subtype="ANGLE", update=_changed)
    S.ak_calage_apres = BoolProperty(name="Caler aussi ceux d'après", default=True, update=_changed)
    S.ak_calage_miroir = BoolProperty(name="Ceux d'après dans l'autre sens", description="Pour un intermédiaire : l'avant et l'après viennent tous les deux au milieu", default=True, update=_changed)


def unregister():
    S = bpy.types.Scene
    del S.ak_calage, S.ak_calage_angle, S.ak_calage_apres, S.ak_calage_miroir
    bpy.utils.unregister_class(AK_OT_pelure_calage)
