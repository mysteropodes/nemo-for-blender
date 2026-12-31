"""L'effet Feu dans le volet Effets : ses groupes de réglages, le bouton qui le calcule, et l'avancement. On continue à travailler pendant le calcul."""
from functools import partial
import bpy
from bpy.props import IntProperty
from . import fx_groupes_ui, reperes
from .film import Echec
from .fx_feu import garde
from .fx_feu_pose import Calcul, a_refaire, calcule, feux, pose
from .fx_feu_table import KIND
from .ralenti_ui import barre
from .reperes import T, comp_view, partout

_route = {}                                             # le calcul en cours : « c »
_poignee = None


def _redessine():
    for a in partout(bpy.context):
        if a.type in {"VIEW_3D", "NLA_EDITOR"}:
            a.tag_redraw()


def ici(o, i):
    """Le calcul en cours est-il pour cet effet ?"""
    c = _route.get("c")
    return c if c and c.q.nom == o.name and c.q.i == i else None


class AK_OT_feu(bpy.types.Operator):
    "Calculer les flammes de ce calque pour toute la compo. On peut continuer à travailler pendant ce temps. À refaire quand le calque bouge autrement, ou quand la taille, le vent ou la force du feu changent ; les couleurs, la fumée et les braises se règlent sans recalculer"
    bl_idname = "nemo_kit.feu"
    bl_label = "Calculer le feu"
    bl_options = {"REGISTER"}                           # c'est AK_OT_feu_pose qui change la compo, et qui s'annule
    i: IntProperty(options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.object is not None and bool(feux(context.object))

    def lequel(self, o):
        L = feux(o)
        return self.i if self.i in L else L[0]

    def execute(self, context):
        en_cours = _route.pop("c", None)                # une commande écrite passe devant le calcul parti tout seul
        if en_cours:
            en_cours.ferme()
        o = context.object
        i = self.lequel(o)
        try:
            calcule(o, i)
        except (Echec, OSError, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}

    def invoke(self, context, event):
        if bpy.app.background:
            return self.execute(context)
        if _route:
            return {"CANCELLED"}
        o = context.object
        try:
            c = Calcul(o, self.lequel(o))
        except (Echec, OSError, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        _route["c"] = c
        c.lance()
        self.timer = context.window_manager.event_timer_add(.1, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        c = _route.get("c")
        if c is None or event.type == "ESC" and event.value == "PRESS":
            self.ferme(context)
            return {"CANCELLED"}
        if event.type != "TIMER":
            return {"PASS_THROUGH"}
        _redessine()
        if not c.fini:
            return {"PASS_THROUGH"}
        if c.faute:
            self.report({"WARNING"}, str(c.faute))
            self.ferme(context)
            return {"CANCELLED"}
        context.window_manager.event_timer_remove(self.timer)
        bpy.app.timers.register(partial(_pose, context.window), first_interval=.01)
        return {"FINISHED"}

    def ferme(self, context):
        c = _route.pop("c", None)
        if c:
            c.ferme()
        context.window_manager.event_timer_remove(self.timer)
        _redessine()

    def cancel(self, context):
        self.ferme(context)


def _pose(fenetre):
    """Juste après : la compo ne change pas pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.feu_pose.poll():
                bpy.ops.nemo_kit.feu_pose("EXEC_DEFAULT", True)
    c = _route.pop("c", None)
    if c:                                               # le calque est parti entre-temps : ces images, écrites ici, ne servent à personne
        c.ferme()
    _redessine()


class AK_OT_feu_pose(bpy.types.Operator):
    "Donner au calque les flammes qui viennent d'être calculées"
    bl_idname = "nemo_kit.feu_pose"
    bl_label = "Calculer le feu"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        c = _route.get("c")
        o = bpy.data.objects.get(c.q.nom) if c and c.fini else None
        return o is not None and c.q.i in feux(o)

    def execute(self, context):
        c = _route.pop("c")
        pose(bpy.data.objects[c.q.nom], c.q.i, c)
        c.ferme(True)
        T().redraw()
        return {"FINISHED"}


class AK_OT_feu_stop(bpy.types.Operator):
    "Arrêter le calcul du feu. Celui d'avant, s'il y en avait un, reste"
    bl_idname = "nemo_kit.feu_stop"
    bl_label = "Arrêter le calcul"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        c = _route.pop("c", None)
        if c:
            c.ferme()
        _redessine()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def draw(c, o, i, shown, lines):
    """Le bouton du calcul, puis les groupes. shown : les réglages utiles en ce moment ; lines([réglages]) dessine leurs lignes"""
    b = c.column(align=True)
    k = ici(o, i)
    if k:
        b.progress(factor=k.part, text="Calcul du feu")
        b.operator("nemo_kit.feu_stop", icon="X")
    else:
        neuf = garde(o, i) is None
        if a_refaire(o, i):
            b.operator("nemo_kit.feu", text="Calculer le feu" if neuf else "Recalculer le feu", icon="PLAY" if neuf else "FILE_REFRESH").i = i
            b.label(text="Les flammes apparaîtront une fois calculées" if neuf else "Un réglage du feu ou le calque a changé", icon="INFO")
    fx_groupes_ui.draw(c, o, i, KIND, shown, lines)


def _draw():
    c = _route.get("c")
    if c and comp_view(bpy.context):
        barre(c.part, "Calcul du feu")


classes = (AK_OT_feu, AK_OT_feu_pose, AK_OT_feu_stop)


def register():
    global _poignee
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    c = _route.pop("c", None)
    if c:
        c.ferme()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
