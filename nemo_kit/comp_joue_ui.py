"""La lecture d'une compo posée, dans les Propriétés : chaque réglage agit tout de suite"""
import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty
from . import comp_joue as joue, panes
from .comp_lu import comp_of
from .reperes import T

LISTS = (("Une fois", "Elle se joue, puis garde sa dernière image"), ("En boucle", "Elle recommence sans fin"), ("Aller-retour", "Elle repart en arrière à chaque bout"),
         ("À l'envers", "De la dernière image à la première"), ("Une seule image", "Elle reste sur l'image choisie, qui peut s'animer : une bouche, une pose"))
NAMES = {"vitesse": "ak_joue_vitesse", "debut": "ak_joue_de", "fin": "ak_joue_a", "decale": "ak_joue_decale", "tours": "ak_joue_tours"}


def _get(key):
    def get(k):
        v = joue.values(k)
        if key == "debut" and v["anime"]:
            return joue.shown(k, bpy.context.scene)
        return joue.bounds(k, v)[key == "fin"] if key in {"debut", "fin"} and joue.placed(k) else v[key]
    return get


def _set(key):
    def put(k, x):
        if joue.placed(k) and T():
            joue.play(k, bpy.context.scene, **{key: x})
            T().redraw()
    return put


def draw(l, k):
    mode = joue.values(k)["mode"]
    v = panes.line(l, "Lecture")
    v.prop(k, "ak_joue_mode", text="")
    if joue.STATE in k:
        v.operator("nemo_kit.comp_lecture", text="", icon="LOOP_BACK")
    if joue.STATE not in k:
        return
    if mode == joue.STILL:
        on = bool(joue.values(k)["anime"])

        def watch(r):
            r.operator("nemo_kit.comp_images", text="", icon="PREVIEW_RANGE", emboss=on, depress=on)
        panes.line(l, "Image", watch).prop(k, NAMES["debut"], text="")
        return
    panes.line(l, "Vitesse").prop(k, NAMES["vitesse"], text="")
    r = panes.line(l, "De, à")
    r.prop(k, NAMES["debut"], text="")
    r.prop(k, NAMES["fin"], text="")
    if joue.loops(k):
        panes.line(l, "Décalage").prop(k, NAMES["decale"], text="")
        panes.line(l, "Tours").prop(k, NAMES["tours"], text="")


class AK_OT_comp_lecture(bpy.types.Operator):
    "Revenir à la lecture ordinaire : une fois, à vitesse normale"
    bl_idname, bl_label, bl_options = "nemo_kit.comp_lecture", "Lecture ordinaire", {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        from .comp_ui import use
        return use(context) is not None

    def execute(self, context):
        from .comp_ui import use
        joue.reset(use(context), context.scene)
        T().redraw()
        return {"FINISHED"}


class AK_OT_comp_images(bpy.types.Operator):
    "Changer d'image en cours de route : chaque nouvelle image choisie pose une clé à la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.comp_images", "Animer l'image montrée", {"REGISTER", "UNDO"}
    poll = AK_OT_comp_lecture.poll

    def execute(self, context):
        from .comp_ui import use
        k, s = use(context), context.scene
        x, on = joue.shown(k, s), not joue.values(k)["anime"]
        if on:
            k[joue.STATE] = {**joue.values(k), "anime": 1}
            joue.swap(k, s, x)
        else:
            k[joue.STATE] = {**joue.values(k), "anime": 0}
            joue.play(k, s, debut=x)
        T().redraw()
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_comp_lecture)
    bpy.utils.register_class(AK_OT_comp_images)
    O, skip = bpy.types.Object, {"options": {"SKIP_SAVE"}}
    O.ak_joue_mode = EnumProperty(name="Lecture de la compo", items=[(str(i), n, d, i) for i, (n, d) in enumerate(LISTS)], get=_get("mode"), set=_set("mode"), **skip)
    O.ak_joue_vitesse = FloatProperty(name="Vitesse de la compo", description="200 % : deux fois plus vite", min=1, max=10000, soft_max=400, precision=0, step=100, subtype="PERCENTAGE", get=_get("vitesse"), set=_set("vitesse"), **skip)
    O.ak_joue_de = IntProperty(name="Première image lue", description="Comptée dans la compo", get=_get("debut"), set=_set("debut"), **skip)
    O.ak_joue_a = IntProperty(name="Dernière image lue", description="Comptée dans la compo", get=_get("fin"), set=_set("fin"), **skip)
    O.ak_joue_decale = IntProperty(name="Décalage de la boucle", description="Prend la boucle en route, tant d'images plus loin : deux copies de la même compo ne bougent plus ensemble", soft_min=0, get=_get("decale"), set=_set("decale"), **skip)
    O.ak_joue_tours = IntProperty(name="Nombre de tours", description="Zéro : jusqu'à la fin de la compo qui la contient", min=0, max=10000, get=_get("tours"), set=_set("tours"), **skip)


def unregister():
    O = bpy.types.Object
    del O.ak_joue_mode, O.ak_joue_vitesse, O.ak_joue_de, O.ak_joue_a, O.ak_joue_decale, O.ak_joue_tours
    bpy.utils.unregister_class(AK_OT_comp_images)
    bpy.utils.unregister_class(AK_OT_comp_lecture)
