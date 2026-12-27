"""Choisir le fond ou le contour du dessin image par image, puis dessiner aussitôt.
Une fenêtre de Blender mange le clic qui la ferme : ce clic est rejoué pour l'outil tenu, sinon le premier trait serait perdu."""
import bpy
from bpy.props import EnumProperty
from . import flybar, pastilles, strokes2d, vue_prise
from .peinture import FILL, LINE

GESTES = ("nemo_kit.trait_espace", "nemo_kit.stroke", "nemo_kit.stroke_guided", "nemo_kit.bucket")     # le premier qui se dit prêt, dans l'ordre des raccourcis


def _op(name):
    a, b = name.split(".")
    return getattr(getattr(bpy.ops, a), b)


def geste(context):
    """Ce que ferait un appui dans la vue avec l'outil tenu, ou None"""
    k = next((n for n in GESTES if _op(n).poll()), None)
    return k or ("grease_pencil.brush_stroke" if strokes2d.tool(context) == "BRUSH" and _op("grease_pencil.brush_stroke").poll() else None)


def _vue(window, x, y):
    """(vue, sa région) sous la souris, si aucun volet ne passe par-dessus"""
    for a in window.screen.areas:
        if a.type == "VIEW_3D" and a.x <= x < a.x + a.width and a.y <= y < a.y + a.height:
            r = next(q for q in a.regions if q.type == "WINDOW")
            x0, y0, x1, y1 = vue_prise.libre(a)
            return (a, r) if x0 <= x - r.x < x1 and y0 <= y - r.y < y1 else None
    return None


class AK_OT_color_reprise(bpy.types.Operator):
    "Rejouer le clic qui vient de fermer le choix de la couleur"
    bl_idname = "nemo_kit.color_reprise"
    bl_label = "Reprendre le trait"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if event.type != "LEFTMOUSE" or event.value != "PRESS" or event.shift or event.ctrl or event.alt or event.oskey:
            return {"CANCELLED"}
        v = _vue(context.window, event.mouse_x, event.mouse_y)
        if not v:
            return {"CANCELLED"}
        with context.temp_override(area=v[0], region=v[1]):
            c = bpy.context
            k = None if flybar.hit(c, event.mouse_x - v[1].x, event.mouse_y - v[1].y) else geste(c)
            if k:
                _op(k)("INVOKE_DEFAULT")
        return {"FINISHED"}


def _reprend(window):
    """Au tour suivant : la fenêtre du choix est alors vraiment partie"""
    if window in list(bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=window):
            bpy.ops.nemo_kit.color_reprise("INVOKE_DEFAULT")


class AK_OT_color_choix(bpy.types.Operator):
    "Choisir la couleur du dessin"
    bl_idname = "nemo_kit.color_choix"
    bl_label = "Couleur"
    bl_options = {"INTERNAL"}
    what: EnumProperty(items=[(FILL, "Fond", ""), (LINE, "Contour", "")])

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=220)

    def draw(self, context):
        pastilles.choose(self.layout, context, self.what)
        self.layout.prop(context.scene.ak_flot, "rempli" if self.what == FILL else "contour")

    def execute(self, context):
        return {"FINISHED"}

    def cancel(self, context):
        w = context.window
        bpy.app.timers.register(lambda: _reprend(w), first_interval=0)


classes = (AK_OT_color_reprise, AK_OT_color_choix)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
