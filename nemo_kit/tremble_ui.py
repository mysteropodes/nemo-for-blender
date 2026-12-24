"""Le volet « Trait qui tremble » d'un calque de dessin : le poser, le régler, l'enlever"""
import bpy
from bpy.props import EnumProperty
from . import anim2d, couleur, docking, tremble
from .reperes import in_comp

READY = {"SOFT": ("Discret", {"force": 1.5, "taille": 90.0, "cadence": 3, "epais": 5.0}), "ALIVE": ("Vivant", {"force": 3.0, "taille": 60.0, "cadence": 2, "epais": 10.0}), "WILD": ("Nerveux", {"force": 8.0, "taille": 35.0, "cadence": 2, "epais": 25.0})}


def line(context):
    """Le calque de trait choisi ; pour un calque de couleur, celui qu'il suit"""
    o = context.object
    return (couleur.line_of(o) or o) if anim2d.drawn(o) else None


class AK_OT_tremble(bpy.types.Operator):
    "Un dessin tenu reste vivant : le trait tremble un peu, sa couleur avec lui. Rien n'est redessiné"
    bl_idname = "nemo_kit.tremble"
    bl_label = "Trait qui tremble"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("TOGGLE", "Trait qui tremble", ""), ("OFF", "Enlever", ""), *((k, v[0], "") for k, v in READY.items())], options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and line(context) is not None

    def execute(self, context):
        o = line(context)
        if self.do == "OFF" or self.do == "TOGGLE" and tremble.on(o):
            tremble.drop(o)
        else:
            tremble.put(o)
            for k, v in READY.get(self.do, ("", {}))[1].items():
                o[tremble.KEY + k] = v
        o.update_tag()
        anim2d.sync()
        return {"FINISHED"}


class AK_PT_tremble(bpy.types.Panel):
    bl_label = "Trait qui tremble"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Propriétés"
    bl_order = 1
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene) and context.scene.ak_2d and line(context) is not None

    def draw(self, context):
        l, o = self.layout, line(context)
        r = l.row(align=True)
        for k, (name, V) in READY.items():
            r.operator("nemo_kit.tremble", text=name, depress=tremble.on(o) and all(abs(o[tremble.KEY + q] - v) < 1e-4 for q, v in V.items())).do = k
        if not tremble.on(o):
            return
        c = l.column(align=True)
        for k, q in tremble.TABLE.items():
            c.prop(o, tremble.path(k), text=q[0])
        l.operator("nemo_kit.tremble", text="Enlever", icon="TRASH").do = "OFF"


classes = (AK_OT_tremble, AK_PT_tremble)
FIND = [("Trait qui tremble", "Boil, bouillonnement, ligne vivante, line boil, wiggle, bruit, tremblement du trait", "nemo_kit.tremble", {"do": "TOGGLE"}, 0)]


def register():
    for c in classes:
        bpy.utils.register_class(c)
    anim2d.VIEWS.append(tremble.view)


def unregister():
    if tremble.view in anim2d.VIEWS:
        anim2d.VIEWS.remove(tremble.view)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
