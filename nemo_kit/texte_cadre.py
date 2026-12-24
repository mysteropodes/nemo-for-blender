"""L'outil Texte à la souris, comme dans After : cliquer écrit à partir de ce point, tirer dessine un cadre où le texte passe à la ligne"""
import bpy
from . import canvas, nouveau_calque, texte_poignees
from .gfx import Pen
from .outil_actif import focus
from .rulers import rgb
from .tools import under
from .units import comp_view
from .vue_prise import on_plane

GRAIN = 4                                               # pixels avant qu'un clic devienne un cadre
_now = []                                               # le cadre en cours, à plat : x0, y0, x1, y1
_handle = None


def write(context, o):
    """Le texte est ouvert, tout son contenu choisi : on peut taper"""
    focus(context, o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.font.select_all()


def new(context, a, b=None):
    """Un calque texte au point a ; b : le coin d'en face de son cadre"""
    o = nouveau_calque.text(context)                    # couleurs des pastilles, nom qui suit le contenu
    if b:
        cu = o.data
        cu.align_y, cu.overflow = "TOP", "TRUNCATE"     # ce qui dépasse du cadre ne se voit pas
        q = cu.text_boxes[0]
        q.width, q.height, q.y = abs(b.x - a.x), abs(b.y - a.y), -cu.size      # Blender commence un cadre une ligne au-dessus de son point
        cu[texte_poignees.TOP] = 0.0
    o.location.xy = (min(a.x, b.x), max(a.y, b.y)) if b else a.xy
    return o


class AK_OT_text_draw(bpy.types.Operator):
    "Cliquer : écrire à partir de ce point. Glisser : dessiner le cadre du texte, qui passe à la ligne tout seul"
    bl_idname, bl_label = "nemo_kit.text_draw", "Écrire dans la compo"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        if not comp_view(context):
            return {"PASS_THROUGH"}
        self.a = event.mouse_region_x, event.mouse_region_y
        o = under(context, on_plane(context, *self.a), {"FONT"})
        if o:
            write(context, o)
            return {"FINISHED"}
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        b = event.mouse_region_x, event.mouse_region_y
        far = max(abs(x - y) for x, y in zip(self.a, b)) >= GRAIN
        context.area.tag_redraw()
        if event.type in {"ESC", "RIGHTMOUSE"}:
            _now.clear()
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE" and (far or _now):
            t = canvas.of(context)
            _now[:] = *t.flat(*self.a), *t.flat(*b)
        if event.type != "LEFTMOUSE" or event.value != "RELEASE":
            return {"RUNNING_MODAL"}
        _now.clear()
        write(context, new(context, on_plane(context, *self.a), on_plane(context, *b) if far else None))
        return {"FINISHED"}


def _draw():
    if _now:
        p, t = Pen(), canvas.of(bpy.context)
        x0, x1 = sorted(round(v) for v in _now[::2])
        y0, y1 = sorted(round(v) for v in _now[1::2])
        for q in ((x0, y0, x1 + 1, y0 + 1), (x0, y1, x1 + 1, y1 + 1), (x0, y0, x0 + 1, y1 + 1), (x1, y0, x1 + 1, y1 + 1)):
            t.bar(p, *q, rgb("4C9BFF"))
        with t.draw():
            p.flush()


def register():
    global _handle
    bpy.utils.register_class(AK_OT_text_draw)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    bpy.utils.unregister_class(AK_OT_text_draw)
