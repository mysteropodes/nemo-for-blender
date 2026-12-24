"""Le panneau de l'effet Particules : les modèles, les groupes repliables, les courbes de la vie d'un grain."""
import bpy
from bpy.props import IntProperty, StringProperty
from . import fx, fx_grains_table as table, fx_grains_vie as vie, fx_groupes_ui
from .comp import pixels
from .fx_cartes import blank
from .fx_pile import path, prop, stack
from .reperes import T

LIFE = "cours"                                          # un groupe du panneau seulement : ses courbes ne se posent pas dans la timeline
LAYERS = {q[0] for q in table.PARAMS if q[2] == table.L}
KEPT = LAYERS | {"graine", "fond", "source"}            # ce qu'un modèle ne touche pas quand l'émetteur est le calque


def here(context, i):
    o = context.object
    return o if o and any(n == i and k == table.KIND for n, k, _on in stack(o)) else None


def model(o, i, name, s):
    """Pose un modèle : ce qu'il ne dit pas revient au départ. Les réglages qui ont des clés et les calques choisis restent"""
    P, shape = table.MODELS[name]
    w, h = pixels(s)
    layer = int(o.get(prop(i, "source"), 0)) in (4, 5)  # semé depuis un calque : il reste l'émetteur
    keyed = {c.data_path for c in T().curves_of(o)}
    for q in table.PARAMS:
        k = q[0]
        if k in LAYERS or k == "graine" or layer and k in KEPT or path(i, k) in keyed:
            continue
        v = P.get(k, q[3])
        if k in table.SPREAD:                           # les modèles sont écrits pour 1920 × 1080
            v = v * (w / 1920 if k == "large" and P.get("source") == 1 else h / 1080)
        o[prop(i, k)] = tuple(v) if q[2] == table.C else float(v)
    if P.get("emission") == 1 and path(i, "depart") not in keyed:        # une salve part de l'image où l'on est
        o[prop(i, "depart")] = max(0.0, (s.frame_current - s.frame_start) * s.render.fps_base / s.render.fps)
    vie.write(vie.tree(o, i), {**vie.START, **shape})
    o.update_tag()
    fx.rebuild(o)


class AK_OT_grains_model(bpy.types.Operator):
    "Remplacer les réglages par ceux de ce modèle"
    bl_idname = "nemo_kit.grains_model"
    bl_label = "Modèle de particules"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty()
    name: StringProperty()

    def execute(self, context):
        o = here(context, self.i)
        if o is None or self.name not in table.MODELS:
            return {"CANCELLED"}
        model(o, self.i, self.name, context.scene)
        return {"FINISHED"}

    def invoke(self, context, event):
        if self.name:
            return self.execute(context)
        i = self.i

        def draw(menu, _context):
            for n in table.MODELS:
                b = menu.layout.operator("nemo_kit.grains_model", text=n)
                b.i, b.name = i, n
        context.window_manager.popup_menu(draw, title="Modèle de particules")
        return {"FINISHED"}


def draw(c, o, i, shown, lines):
    """shown : les réglages utiles en ce moment ; lines([réglages]) dessine leurs lignes"""
    b = blank(c, "Modèle").operator("nemo_kit.grains_model", text="Choisir…", icon="PRESET")
    b.i, b.name = i, ""

    def life(g):
        if g != "grain":
            return
        c.separator(factor=.4)
        if fx_groupes_ui.title(c, o, i, LIFE, "Au fil de la vie"):
            for k in ("taille", "opacite") + (("couleur",) if int(o.get(prop(i, "teinte"), 0)) in (2, 3) else ()):
                vie.ui(c, o, i, k)
    fx_groupes_ui.draw(c, o, i, table.KIND, shown, lines, after=life)


classes = (AK_OT_grains_model,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
