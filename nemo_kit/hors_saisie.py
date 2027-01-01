"""Les commandes de calque qu'on peut lancer pendant l'écriture d'un texte, les points d'une forme ou le dessin : elles terminent d'abord ce travail, puis agissent sur le calque.
Une touche frappée dans la vue reste à ce qu'on est en train de faire : Cmd+C y copie des lettres."""
import bpy
from .reperes import in_comp

MODES = {"EDIT_TEXT", "EDIT_CURVE", "PAINT_GREASE_PENCIL", "EDIT_GREASE_PENCIL", "SCULPT_GREASE_PENCIL", "PAINT_TEXTURE"}
SOURIS = {"LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE", "NONE", "TIMER", "RET", "NUMPAD_ENTER"}
quitte = []                                             # la sortie du mode en cours : l'interface la donne (tools.leave)


def libre(context):
    """La commande peut partir : aucun travail en cours, ou un travail qu'elle sait terminer"""
    return context.mode == "OBJECT" or context.mode in MODES and in_comp(context.scene)


def _ouvert(o):
    """Ses lettres ou ses points ne sont écrits dans le calque qu'à la sortie"""
    return o.mode == "EDIT" and o.type in {"FONT", "CURVE"}


def termine(op, context, dessin=True):
    """Garde ce qui vient d'être écrit, et sort. dessin : quitte aussi le pinceau → y avait-il un travail en cours ?"""
    if not in_comp(context.scene):
        return False
    vl, was = context.view_layer, context.view_layer.objects.active
    fait = context.mode in MODES and (dessin or was is not None and _ouvert(was))
    if fait:
        quitte[0](op, context)
    for o in [o for o in vl.objects if o is not None and _ouvert(o) and o != was]:       # un autre calque a été choisi pendant l'écriture : elle attend toujours
        vl.objects.active, fait = o, True
        bpy.ops.object.mode_set(mode="OBJECT")
    if fait:
        vl.objects.active = was
    return fait


def _tape(context, event):
    """Une touche, pendant le travail, la souris sur la vue"""
    a, r = context.area, context.region
    return context.mode != "OBJECT" and a is not None and a.type == "VIEW_3D" and r is not None and r.type == "WINDOW" and event.type not in SOURIS and (event.ctrl or event.oskey)


def finit(dessin=True):
    """Pour une commande : termine le travail en cours avant d'agir"""
    def pose(cls):
        appel, fais = getattr(cls, "invoke", None), cls.execute

        def invoke(self, context, event):
            if _tape(context, event):
                return {"PASS_THROUGH"}
            if appel is None:
                return self.execute(context)
            termine(self, context, dessin)
            return appel(self, context, event)

        def execute(self, context):
            if termine(self, context, dessin) and "UNDO" not in cls.bl_options:
                bpy.ops.ed.undo_push(message=cls.bl_label)
            return fais(self, context)
        cls.invoke, cls.execute = invoke, execute
        return cls
    return pose
