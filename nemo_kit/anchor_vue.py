"""La cible de l'ancrage dans la vue, et l'anneau de rotation posé sur elle"""
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Matrix, Vector
from . import reperes
from .anchor import able
from .ancre import on, world
from .gfx import Pen
from .reperes import T, in_comp
from .style import rgb


def marks(context):
    """Les calques dont on montre la cible : tous avec l'outil Y, sinon ceux dont l'ancrage est animé (le point de Blender reste sur l'origine du dessin)"""
    try:
        if context.region_data is None or context.mode != "OBJECT" or not in_comp(context.scene) or not context.space_data.overlay.show_overlays or context.screen.is_animation_playing:
            return []
        from .outil_actif import current
        k = current(context)
        return [o for o in context.selected_objects if (k == "ANCHOR" or on(o)) and able(o)] if k in {"SELECT", "ROTATE", "ANCHOR"} else []
    except (AttributeError, ReferenceError):
        return []


def _draw():
    """La cible d'After : un rond et une croix"""
    c = bpy.context
    try:
        p, u = Pen(), T().px if T() else (lambda v: v)
        from .rulers import rgb
        from .snap import mark
        for w3 in mark or [world(o) for o in marks(c)]:
            q = location_3d_to_region_2d(c.region, c.region_data, w3)
            if q is None:
                continue
            for col, w, r in ((rgb("10141C"), 3.2, 5.5), (rgb("FFFFFF"), 1.2, 4.5)):
                p.dot(q.x, q.y, u(r), (0, 0, 0, 0), col, u(w))
                for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    p.line([(q.x + x * u(3), q.y + y * u(3)), (q.x + x * u(9), q.y + y * u(9))], col, u(w))
        p.flush()
    except ReferenceError:
        pass


def turning(context):
    """Calques à ancrage animé, avec l'outil Rotation : l'anneau de Blender se poserait sur l'origine du dessin"""
    try:
        if context.mode != "OBJECT" or not in_comp(context.scene):
            return []
        from .outil_actif import current
        L = [o for o in context.selected_objects if not o.hide_select]
        return L if any(on(o) for o in L) and current(context) == "ROTATE" else []
    except (AttributeError, ReferenceError):
        return []


class AK_GGT_turn(bpy.types.GizmoGroup):
    """L'anneau de rotation, posé sur le point d'ancrage"""
    bl_idname = "AK_GGT_turn"
    bl_label = "Rotation autour du point d'ancrage"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"3D", "PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and context.space_data.overlay.show_overlays and bool(turning(context))

    def setup(self, context):
        for i, h in enumerate(("FF3352", "8BDC00", "2890FF")):
            g = self.gizmos.new("GIZMO_GT_dial_3d")
            q = g.target_set_operator("transform.rotate")
            q.constraint_axis, q.orient_type, q.release_confirm = tuple(i == j for j in range(3)), "LOCAL", True
            g.draw_options, g.line_width, g.color, g.alpha, g.color_highlight, g.alpha_highlight = {"CLIP"}, 3, rgb(h)[:3], .9, (1, 1, 1), 1

    def draw_prepare(self, context):
        L = turning(context)
        if not L:
            return
        c = sum((world(o) for o in L), Vector()) / len(L)
        m = L[0].matrix_world.to_quaternion().to_matrix().to_4x4()
        for g, a in zip(self.gizmos, (Matrix.Rotation(1.5708, 4, "Y"), Matrix.Rotation(-1.5708, 4, "X"), Matrix())):
            g.matrix_basis = Matrix.Translation(c) @ m @ a
            g.hide = a != Matrix() and not any(reperes.is_3d(o) for o in L)


_handle = None
classes = (AK_GGT_turn,)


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
