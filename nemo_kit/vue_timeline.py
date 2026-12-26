"""La timeline du kit sous une vue 3D : un bouton de l'en-tête de la vue l'ouvre en bas de cette vue, le clic suivant la referme.
Blender ne laisse pas une extension créer un éditeur, ni dessiner la timeline par-dessus la 3D avec tous ses gestes : ce qui
s'ouvre ici est la vraie timeline du kit, dans une Dope Sheet, et tout y marche comme dans l'espace Motion."""
import bpy
from . import reperes, zones

PART = .3                                               # la part de la vue que prend la timeline, en bas
ECART = 24                                              # l'écart entre deux zones voisines : 7 points sur un écran Retina, plus si l'interface est agrandie


def dessous(w, a):
    """La timeline du kit collée sous cette vue 3D, de la même largeur, ou None. La petite timeline de Blender et sa Dope Sheet n'en sont pas"""
    if w is None or a is None:
        return None
    for q in w.screen.areas:
        kit = q.type == "DOPESHEET_EDITOR" and q.ui_type == "DOPESHEET" and not reperes.a_blender(q.spaces.active)
        if kit and abs(q.x - a.x) <= 8 and abs(q.width - a.width) <= 8 and 0 <= a.y - (q.y + q.height) <= ECART:
            return q
    return None


def ouvre(w, a):
    """Coupe le bas de la vue 3D et y met la timeline ; rend la nouvelle zone. Blender rend toujours neuve la plus petite des deux"""
    avant = {q.as_pointer() for q in w.screen.areas}
    with zones.ctx(w, a):
        bpy.ops.screen.area_split("EXEC_DEFAULT", direction="HORIZONTAL", factor=PART)
    q = next((q for q in w.screen.areas if q.as_pointer() not in avant), None)
    if q:
        zones.habille(q, "TIME")
    return q


def ferme(w, a, q):
    """Rend sa place à la vue 3D : c'est elle qui s'étend sur la timeline. Fermer la timeline seule pourrait donner sa place à
    une autre voisine, la petite timeline de Blender par exemple"""
    milieu = lambda z: (z.x + z.width // 2, z.y + z.height // 2)
    try:
        with zones.ctx(w, a):
            bpy.ops.screen.area_join("EXEC_DEFAULT", source_xy=milieu(a), target_xy=milieu(q))
    except (RuntimeError, TypeError):
        zones.ferme(w, q)


class AK_OT_vue_timeline(bpy.types.Operator):
    "Ouvrir la timeline de Nemo Kit en bas de cette vue 3D, ou la refermer"
    bl_idname, bl_label = "nemo_kit.vue_timeline", "Timeline sous la vue"

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def execute(self, context):
        w, a = context.window, context.area
        q = dessous(w, a)
        if q:
            ferme(w, a, q)
        elif not ouvre(w, a):
            return {"CANCELLED"}
        return {"FINISHED"}


def bouton(l, context):
    """Le bouton de l'en-tête de la vue, enfoncé quand la timeline est ouverte dessous"""
    l.operator("nemo_kit.vue_timeline", text="", icon="TIME", depress=dessous(context.window, context.area) is not None)


classes = (AK_OT_vue_timeline,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
