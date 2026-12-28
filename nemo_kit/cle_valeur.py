"""Double-clic sur une clé : sa valeur se tape dans une boîte, sans y amener la tête de lecture"""
import bpy
from bpy.props import FloatVectorProperty, IntProperty, StringProperty
from . import drawings, fx, source_text, temps_lecture, tl_data, tl_keys, decor_objets
from .tl_ops_base import UNDO
from .units import T


def frames(context, o, p, ci, f):
    """Les images des clés à changer : celle du clic, et les autres clés choisies de la même propriété"""
    K = {round(k.co.x, 2) for fc in T().curves_for(o, p, ci) for k in fc.keyframe_points if k.select_control_point}
    return sorted(K | {round(f, 2)})


def cells(o, p, ci):
    """Les composantes qui se tapent. Aucune pour un tracé, un texte ou une couleur"""
    q = fx.spec(o, p)
    if p in (drawings.PATH, source_text.PATH) or q and q[2][2] not in {fx.F, fx.I}:
        return []
    return [i for i, _s in T().value_cells(o, p) if (ci is None or i in (ci, None)) and i != ""][:4]


class AK_OT_key_value(bpy.types.Operator):
    "Taper la valeur de cette clé, et des autres clés choisies de la même propriété"
    bl_idname, bl_label, bl_options = "nemo_kit.key_value", "Valeur de la clé", UNDO
    name: StringProperty(options={"HIDDEN"})
    path: StringProperty(options={"HIDDEN"})
    index: IntProperty(default=-1, options={"HIDDEN"})
    frame: bpy.props.FloatProperty(options={"HIDDEN"})
    value: FloatVectorProperty(name="Valeur", size=4, precision=2)

    def setup(self, context):
        self.o, self.ci = decor_objets.trouve(context.scene, self.name), None if self.index < 0 else self.index
        self.cells = cells(self.o, self.path, self.ci) if self.o else []
        return bool(self.cells) and not self.o.hide_select

    def at(self, context, f, do):
        """Fait do() avec la scène à l'image de la clé, puis revient"""
        sc = context.scene
        now, g = sc.frame_current, temps_lecture.when(sc, self.o, f)
        if g is None:                                   # la compo posée ne passe jamais par cette image
            return False
        sc.frame_set(int(g), subframe=g - int(g))
        do()
        sc.frame_set(now)
        return True

    def read(self):
        for n, i in enumerate(self.cells):
            self.value[n] = T().read_value(self.o, self.path, i)

    def invoke(self, context, event):
        if not self.setup(context):
            return {"CANCELLED"}
        if not self.at(context, self.frame, self.read):
            self.report({"INFO"}, "La compo ne montre jamais cette image : sa clé se change dans la compo d'origine")
            return {"CANCELLED"}
        self.was = tuple(self.value)
        return context.window_manager.invoke_props_dialog(self, width=240)

    def draw(self, context):
        l = self.layout
        l.label(text=T().name_of(self.path, self.ci))
        l.use_property_split, l.use_property_decorate = True, False
        for n, i in enumerate(self.cells):
            c = l.column()
            c.activate_init = n == 0
            c.prop(self, "value", index=n, text="" if i is None else tl_data.AXES[i])

    def execute(self, context):
        if not self.setup(context):
            return {"CANCELLED"}
        was = getattr(self, "was", None)
        todo = [(i, self.value[n]) for n, i in enumerate(self.cells) if was is None or abs(self.value[n] - was[n]) > 1e-5]

        def put():
            for i, v in todo:
                T().write_value(self.o, self.path, i, v)
                if not T().key_apart(context, self.o, self.path, i, f):
                    T().key_if_animated(context, self.o, self.path, i)
        for f in frames(context, self.o, self.path, self.ci, self.frame) if todo else ():
            self.at(context, f, put)
        T().redraw()
        return {"FINISHED"}


def ask(context, mx, my):
    """Vrai si une clé était sous ce point et si sa valeur se tape"""
    d = T().key_at(context, mx, my)
    if not d or d[0].hide_select or not cells(*d[:3]):
        return False
    o, p, ci, f = d
    for fc in T().curves_for(o, p, ci):
        for k in fc.keyframe_points:
            if abs(k.co.x - f) < tl_keys.BY_FRAME:
                tl_keys.pick_key(k)
    bpy.ops.nemo_kit.key_value("INVOKE_DEFAULT", True, name=o.name, path=p, index=-1 if ci is None else ci, frame=f)
    return True


def register():
    bpy.utils.register_class(AK_OT_key_value)


def unregister():
    bpy.utils.unregister_class(AK_OT_key_value)
