"""Le panneau de l'effet Particules : les modèles, les groupes repliables, les courbes de la vie d'un grain."""
import bpy
from bpy.props import IntProperty, StringProperty
from . import fx, fx_grains_table as table, fx_grains_vie as vie, tl_data
from .comp import pixels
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


class AK_OT_grains_fold(bpy.types.Operator):
    "Ouvrir ou replier ce groupe. Avec Cmd (Ctrl) : tous les groupes"
    bl_idname = "nemo_kit.grains_fold"
    bl_label = "Ouvrir ou replier"
    i: IntProperty()
    group: StringProperty()

    def invoke(self, context, event):
        o = here(context, self.i)
        if o:
            fold(o, self.i, self.group, event.oskey or event.ctrl)
        return {"FINISHED"}


def fold(o, i, g, all_=False):
    """Ouvre ou replie un groupe, dans le panneau comme dans la timeline"""
    to = not table.folded(tl_data.plis(o), i, g)
    for k in (*table.NAMES, LIFE) if all_ else (g,):
        tl_data.plie(o, [table.mark(i, k)], to != (k in table.SHUT))


def title(c, o, i, g, text):
    shut = table.folded(tl_data.plis(o), i, g)
    r = c.row(align=True)
    r.alignment = "LEFT"
    b = r.operator("nemo_kit.grains_fold", text=text, icon="RIGHTARROW" if shut else "DOWNARROW_HLT", emboss=False)
    b.i, b.group = i, g
    return not shut


def draw(c, o, i, shown, line):
    """shown : les réglages utiles en ce moment ; line(réglage) dessine une ligne"""
    r = c.split(factor=.5, align=True)
    r.label(text="Modèle")
    b = r.operator("nemo_kit.grains_model", text="Choisir…", icon="PRESET")
    b.i, b.name = i, ""
    for g, text, _open, L in table.GROUPS:
        c.separator(factor=.4)
        if title(c, o, i, g, text):
            for q in L:
                if q in shown:
                    line(q)
        if g == "grain":
            c.separator(factor=.4)
            if title(c, o, i, LIFE, "Au fil de la vie"):
                for k in ("taille", "opacite") + (("couleur",) if int(o.get(prop(i, "teinte"), 0)) in (2, 3) else ()):
                    vie.ui(c, o, i, k)


classes = (AK_OT_grains_model, AK_OT_grains_fold)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
