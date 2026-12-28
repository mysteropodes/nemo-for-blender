"""Les deux expressions qu'on tape tous les jours dans After : wiggle et loopOut, posées sur les courbes de la propriété."""
import random
import bpy
from bpy.props import EnumProperty, FloatProperty, StringProperty
from . import anchor, ancre, expr_notes
from .expr_notes import MINE
from .reperes import OPA, ROT, T, is_3d

PROPS = [("location", "Position", ""), ("scale", "Échelle", ""), (ROT, "Rotation", ""), (OPA, "Opacité", "")]


def curves(o, p, make=False):
    t = T()
    fcs = t.curves_for(o, p) if t else []
    if not fcs and make:
        if p == OPA:
            t.prepare_opacity(o)
        if p == ancre.PATH:
            anchor.ensure(o)
        o.keyframe_insert(p, frame=bpy.context.scene.frame_start)
        fcs = t.curves_for(o, p)
    return fcs


def has(o, p):
    return any(m.type in MINE for fc in (T().curves_for(o, p) if T() else ()) for m in fc.modifiers)


KINDS = [("WIGGLE", "wiggle(fréquence, amplitude)", "Tremblement aléatoire autour de la valeur"), ("CYCLE", 'loopOut("cycle")', "Répète les clés en boucle"),
         ("PINGPONG", 'loopOut("pingpong")', "Répète en aller-retour"), ("OFFSET", 'loopOut("offset")', "Répète en repartant de la dernière valeur"), ("NONE", "Supprimer l'expression", "")]


class AK_OT_expression(bpy.types.Operator):
    "Expression sur la propriété"
    bl_idname = "nemo_kit.expression"
    bl_label = "Expression"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(name="Expression", items=KINDS)
    path: StringProperty(default="location", options={"HIDDEN"})
    freq: FloatProperty(name="Fréquence (par seconde)", default=2, min=.05, max=30)
    amp: FloatProperty(name="Amplitude (px, %, °)", default=30, min=0)

    @classmethod
    def poll(cls, context):
        return bool(T()) and bool(context.selected_objects)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self) if self.kind == "WIGGLE" else self.execute(context)

    def draw(self, context):
        c = self.layout.column()
        c.use_property_split = True
        if self.kind == "WIGGLE":
            c.prop(self, "freq")
            c.prop(self, "amp")

    def execute(self, context):
        if self.kind == "NONE":
            from . import liens_lus
            for o in context.selected_objects:
                liens_lus.remove(o, self.path)
            T().redraw()
            return {"FINISHED"}
        fps, done = context.scene.render.fps / context.scene.render.fps_base, 0
        from . import liens_lus
        for o in context.selected_objects:
            if self.kind != "WIGGLE" and not any(len(fc.keyframe_points) > 1 for fc in curves(o, self.path)):
                continue
            if expr_notes.rec(o, self.path) or liens_lus.drivers(o, self.path):       # l'ancienne commanderait encore
                liens_lus.remove(o, self.path)
            try:
                fcs = curves(o, self.path, self.kind == "WIGGLE")
            except (TypeError, RuntimeError):
                continue
            seed = random.random() * 1000
            for fc in fcs:
                for m in [m for m in fc.modifiers if m.type in MINE]:
                    fc.modifiers.remove(m)
                if self.kind == "NONE":
                    done += 1
                    continue
                if self.kind == "WIGGLE":
                    if self.path == "location" and fc.array_index == 2 and not is_3d(o):
                        continue
                    if self.path == ancre.PATH and fc.array_index == 2 and not is_3d(o):
                        continue
                    if self.path == ROT and fc.array_index != 2 and not is_3d(o):
                        continue
                    m = fc.modifiers.new("NOISE")
                    unit = {"location": .01, "scale": .01, ROT: .0174533}.get(self.path, 1.0)
                    m.scale, m.strength, m.offset = fps / self.freq, self.amp * unit * 2, 0
                    m.phase = seed + (0 if self.path == "scale" else fc.array_index * 57.3)     # l'échelle tremble d'un bloc
                    m.depth = 1
                else:
                    if len(fc.keyframe_points) < 2:
                        continue
                    m = fc.modifiers.new("CYCLES")
                    m.mode_before = "NONE"
                    m.mode_after = {"CYCLE": "REPEAT", "PINGPONG": "MIRROR", "OFFSET": "REPEAT_OFFSET"}[self.kind]
                done += 1
                fc.update()
            o.update_tag()
        if not done:
            self.report({"WARNING"}, "Il faut au moins deux clés sur cette propriété")
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


def items(lay, p):
    lay.operator_context = "INVOKE_DEFAULT"
    lay.operator("nemo_kit.expr_open", text="Taper une expression…").path = p
    lay.separator()
    for k, name, _d in KINDS:
        o = lay.operator("nemo_kit.expression", text=name)
        o.kind, o.path = k, p
    from . import expr_notes
    r = expr_notes.rec(bpy.context.object, p) if bpy.context.object else None
    lay.separator()
    lay.operator("nemo_kit.expr_editor", icon="WORDWRAP_ON").path = p
    c = lay.column()
    c.enabled = bool(r)
    for do, name in (("SWITCH", "Désactiver l'expression" if r and r["on"] else "Activer l'expression"), ("FREEZE", "Convertir l'expression en images clés")):
        o = c.operator("nemo_kit.expr", text=name)
        o.do, o.path = do, p


class AK_MT_expr_prop(bpy.types.Menu):
    bl_label = "Expression"

    def draw(self, context):
        items(self.layout, context.window_manager.ak_expr_path or "location")


def _sub(n, p, label):
    return type(f"AK_MT_expr{n}", (bpy.types.Menu,), {"bl_label": label, "bl_idname": f"AK_MT_expr{n}", "draw": lambda self, context: items(self.layout, p)})


_subs = [_sub(n, p, label) for n, (p, label, _d) in enumerate(PROPS)]


class AK_MT_expr(bpy.types.Menu):
    bl_label = "Ajouter une expression"

    def draw(self, context):
        for c in _subs:
            self.layout.menu(c.bl_idname)


classes = (AK_OT_expression, AK_MT_expr_prop, *_subs, AK_MT_expr)


def register():
    bpy.types.WindowManager.ak_expr_path = StringProperty()
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_expr_path
