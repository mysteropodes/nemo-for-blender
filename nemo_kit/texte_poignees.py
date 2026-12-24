"""Retailler le cadre d'un texte pendant qu'on l'écrit, comme dans After : le texte repasse à la ligne, les lettres gardent leur taille.
Hors de l'écriture, les poignées du calque l'agrandissent, comme pour les autres calques."""
import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bpy.app.handlers import persistent
from .cage import PARTS
from .gfx import Pen
from .style import rgb
from .comp import PX
from .units import T, comp_view
from .vue_prise import on_plane

_handle = None
_us = object()
TOP = "ak_haut"                                         # sur le texte : la hauteur du haut de son cadre


# ---------------------------------------------------------------- mesures, dans le repère du calque
def framed(o):
    """Son cadre, s'il en a un"""
    q = o.data.text_boxes[0] if o is not None and o.type == "FONT" and len(o.data.text_boxes) else None
    return q if q and q.width > 0 and q.height > 0 else None


def edges(o):
    """Gauche, bas, droite, haut. Blender range le cadre une ligne au-dessous de son bord"""
    d, q = o.data, framed(o)
    x, y = d.offset_x + q.x, d.offset_y + q.y + d.size
    return x, y - q.height, x + q.width, y


def pulled(E, part, p, least, center=False, keep=False):
    """Les bords une fois la poignée amenée en p. center : le côté d'en face fait le même chemin ; keep : un coin garde les proportions"""
    (u, v), (x0, y0, x1, y1) = PARTS[part], E
    w, h, mx, my = x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2
    k = 2 if center else 1
    W = max(least, (p[0] - (mx if center else x0 if u > 0 else x1)) * u * k) if u else w
    H = max(least, (p[1] - (my if center else y0 if v > 0 else y1)) * v * k) if v else h
    if keep and u and v:
        f = max(W / w, H / h, least / w, least / h)
        W, H = w * f, h * f
    if center:
        return mx - W / 2, my - H / 2, mx + W / 2, my + H / 2
    x0, x1 = (x1 - W, x1) if u < 0 else (x0, x0 + W)
    y0, y1 = (y1 - H, y1) if v < 0 else (y0, y0 + H)
    return x0, y0, x1, y1


def sized():
    """La taille des lettres vient de changer : le haut de chaque cadre reprend sa place. Une taille animée garde le cadre de Blender, qui suit les lettres"""
    for d in bpy.data.curves:
        if TOP not in d or d.library or not len(d.text_boxes) or d.animation_data and d.animation_data.action:
            continue
        q, y = d.text_boxes[0], d[TOP] - d.size
        if abs(q.y - y) > 1e-6:
            q.y = y


@persistent
def _listen(*_a):
    bpy.msgbus.clear_by_owner(_us)
    bpy.msgbus.subscribe_rna(key=(bpy.types.TextCurve, "size"), owner=_us, args=(), notify=sized)


def write(o, E):
    d, q = o.data, framed(o)
    q.width, q.height = E[2] - E[0], E[3] - E[1]
    top = E[3] - d.offset_y
    q.x, q.y = E[0] - d.offset_x, top - d.size
    d[TOP] = float(top)
    d.update_tag()


# ---------------------------------------------------------------- à l'écran
def ours(context):
    """Le texte qu'on écrit, s'il a un cadre"""
    try:
        o = context.edit_object
        return o if context.mode == "EDIT_TEXT" and comp_view(context) and context.space_data.overlay.show_overlays and framed(o) else None
    except (AttributeError, ReferenceError):
        return None


def spots(context, o):
    """Les huit poignées, en pixels de la vue ; vide si l'une d'elles ne se voit pas"""
    x0, y0, x1, y1 = edges(o)
    at = lambda u, v: o.matrix_world @ Vector(((x0 + x1 + u * (x1 - x0)) / 2, (y0 + y1 + v * (y1 - y0)) / 2, 0))
    P = [location_3d_to_region_2d(context.region, context.region_data, at(*q)) for q in PARTS]
    return [] if any(p is None for p in P) else P


def hit(context, x, y):
    o = ours(context)
    P = spots(context, o) if o else []
    if not P:
        return None
    m = Vector((x, y))
    near = min(range(8), key=lambda i: (P[i] - m).length)
    return near if (P[near] - m).length < 9 * T().px(1) else None


class AK_OT_text_box(bpy.types.Operator):
    "Retailler le cadre du texte : il repasse à la ligne, les lettres gardent leur taille. Maj : garder les proportions, Cmd ou Ctrl : autour du centre"
    bl_idname, bl_label, bl_options = "nemo_kit.text_box", "Retailler le cadre du texte", {"REGISTER", "UNDO", "INTERNAL"}
    part: bpy.props.IntProperty(min=0, max=7)

    def point(self, context, event):
        o = context.edit_object
        return o.matrix_world.inverted_safe() @ on_plane(context, event.mouse_region_x, event.mouse_region_y, o.matrix_world.translation.z)

    def invoke(self, context, event):
        o = ours(context)
        if not o:
            return {"PASS_THROUGH"}
        self.was = edges(o)
        u, v = PARTS[self.part]
        p = self.point(context, event)                  # la poignée ne saute pas sous la souris au premier mouvement
        self.gap = (self.was[2 if u > 0 else 0] - p.x if u else 0, self.was[3 if v > 0 else 1] - p.y if v else 0)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        o = ours(context)
        if not o:
            return self.done(context, "CANCELLED")
        if event.type in {"ESC", "RIGHTMOUSE"}:
            write(o, self.was)
            return self.done(context, "CANCELLED")
        if event.type in {"MOUSEMOVE", "LEFT_SHIFT", "RIGHT_SHIFT", "LEFT_CTRL", "RIGHT_CTRL", "OSKEY"}:
            p = self.point(context, event)
            E = pulled(self.was, self.part, (p.x + self.gap[0], p.y + self.gap[1]), o.data.size, event.oskey or event.ctrl, event.shift)
            write(o, E)
            context.area.header_text_set(f"Cadre : {(E[2] - E[0]) * PX:.0f} × {(E[3] - E[1]) * PX:.0f} px")
            context.area.tag_redraw()
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return self.done(context, "FINISHED")
        return {"RUNNING_MODAL"}

    def done(self, context, how):
        context.area.header_text_set(None)
        context.area.tag_redraw()
        return {how}


class AK_GT_text_box(bpy.types.Gizmo):
    """Une poignée : zone sensible, sans dessin"""
    bl_idname = "AK_GT_text_box"
    __slots__ = ("part",)

    def draw(self, context):
        pass

    def test_select(self, context, location):
        return 0 if hit(context, *location) == self.part else -1


class AK_GGT_text_box(bpy.types.GizmoGroup):
    bl_idname, bl_label, bl_space_type, bl_region_type, bl_options = "AK_GGT_text_box", "Cadre du texte", "VIEW_3D", "WINDOW", {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return ours(context) is not None

    @classmethod
    def setup_keymap(cls, keyconfig):                   # dès l'appui : sinon Blender commence à choisir des lettres
        km = keyconfig.keymaps.new(name="Nemo Kit : cadre du texte", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS", any=True)
        return km

    def setup(self, context):
        for i in range(8):
            g = self.gizmos.new("AK_GT_text_box")
            g.part, g.use_tooltip = i, False
            g.target_set_operator("nemo_kit.text_box").part = i


def _draw():
    c = bpy.context
    o = ours(c)
    P = spots(c, o) if o else []
    if not P:
        return
    p, u, white, dark = Pen(), T().px, rgb("FFFFFF"), rgb("10141C")
    p.line(P[:4], dark[:3] + (.5,), u(2.4), closed=True)
    p.line(P[:4], white, u(1), closed=True)
    for q in P:
        p.box(q.x, q.y, u(2.6), u(2.6), white, 0, dark, u(1))
    p.flush()


classes = AK_OT_text_box, AK_GT_text_box, AK_GGT_text_box


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")
    bpy.app.handlers.load_post.append(_listen)
    _listen()


def unregister():
    global _handle
    bpy.msgbus.clear_by_owner(_us)
    if _listen in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_listen)
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
