"""« Nettoyer le son… » : la fenêtre des réglages, l'avancement pendant le calcul, puis la pose sur les calques. Lancée par un script, elle fait tout d'une traite"""
import os
import time
from functools import partial
import bpy
from bpy.props import BoolProperty, IntProperty
from . import apercu_son, panes, ralenti_ui, son_propre, son_regle, sound
from .reperes import T, comp_view, in_comp

ECOUTE = 6                                              # secondes jouées par « Écouter »
_etat, _trouve, _poignee = {}, {}, None                 # le calcul en cours ; ce qui est prêt, jusqu'à ce que AK_OT_son_net_pose le branche


def choisis(context):
    """Les calques choisis qui ont du son, et qu'on a le droit de changer"""
    return [o for o in T().picked_layers(context) if o.get("ak_son") and not o.hide_select] if in_comp(context.scene) else []


def travail(L):
    """Fait chaque son une seule fois, même s'il sert à plusieurs calques. L : (fichier d'origine, nettoyage, réglages). Générateur : l'avancement, puis {demande: fichier}"""
    out = {}
    for i, q in enumerate(L):
        g = son_propre.fabrique(*q)
        try:
            while True:
                yield (i + next(g)) / len(L)
        except StopIteration as e:
            out[q] = e.value
    return out


# ---------------------------------------------------------------- écouter avant de valider
_joue = [None]


def tais():
    if _joue[0]:
        _joue[0].stop()
        _joue[0] = None


def essaie(o, scene, net, regle):
    """Joue quelques secondes du calque avec ces réglages, à partir de la tête de lecture"""
    import aud
    import numpy as np
    tais()
    x, rate = son_propre.lit(son_propre.vrai(o))
    a = (scene.frame_current - o["ak_start"]) * scene.render.fps_base / scene.render.fps
    a = int(rate * a) if 0 <= a < len(x) / rate - .5 else 0
    avant = min(a, rate * 4)                            # de quoi apprendre le bruit
    g = son_regle.tout(x[a - avant:a + rate * ECOUTE], rate, net, regle)
    try:
        while True:
            next(g)
    except StopIteration as e:
        _joue[0] = aud.Device().play(aud.Sound.buffer(np.ascontiguousarray(e.value[avant:avant + rate * ECOUTE]), rate))
        _joue[0].volume = apercu_son.FORT[0]


def _ecoute(self, context):
    """Le bouton « Écouter » : un clic joue ; un clic pendant que ça joue fait taire"""
    if not self.ecoute:
        return
    self.ecoute = False                                 # un bouton, pas une case : il ne reste pas enfoncé
    joue, L = _joue[0] and _joue[0].status, choisis(context)
    tais()
    if joue or not L:
        return
    genre = next(c for c in Travail.__subclasses__() if c.bl_idname.split(".")[1] == self.bl_rna.identifier.split("_OT_")[1])      # Blender passe ici la fenêtre sans ses méthodes
    try:
        essaie(L[0], context.scene, *genre.demande(self, L[0]))
    except Exception as e:                              # pas de sortie son, son illisible : les réglages restent possibles
        print("Nemo Kit, écoute :", e)


class Travail:
    """Ce que « Nettoyer le son… » et « Régler le son… » ont en commun : la fenêtre, le calcul, l'avancement. Chacun dit ce qu'il demande pour un calque"""
    ecoute: BoolProperty(name="Écouter", description="Joue six secondes avec ces réglages, à partir de la tête de lecture. Recliquer pour arrêter", update=_ecoute, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and not _etat and bool(choisis(context))

    def ouvre(self, context, mot):
        self.fenetre = True
        return context.window_manager.invoke_props_dialog(self, width=320, confirm_text=mot)

    def execute(self, context):
        tais()
        O = {o.name: o for o in choisis(context)}
        L = {n: (son_propre.vrai(o), *self.demande(o)) for n, o in O.items()}
        if not any(q[1] or q[2] for q in L.values()) and not any(map(son_propre.propre, O.values())):
            self.report({"INFO"}, "Rien à faire : tous les réglages sont à zéro")
            return {"CANCELLED"}
        manque = next((q[0] for q in L.values() if not os.path.isfile(q[0])), None)
        if manque:
            self.report({"WARNING"}, f"Son introuvable : {os.path.basename(manque)}")
            return {"CANCELLED"}
        self.r, self.gen = dict(scene=context.scene.name, L=L), travail(list(dict.fromkeys(q for q in L.values() if q[1] or q[2])))
        if not getattr(self, "fenetre", False):
            try:
                while True:
                    next(self.gen)
            except StopIteration as e:
                _trouve.update(self.r, sons=e.value)
            except Exception as e:                      # disque plein, son illisible
                self.report({"WARNING"}, str(e))
                return {"CANCELLED"}
            return bpy.ops.nemo_kit.son_net_pose("EXEC_DEFAULT", True)
        _etat.update(part=0.0)
        self.timer = context.window_manager.event_timer_add(.01, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "ESC" and event.value == "PRESS":
            self.ferme(context)
            return {"CANCELLED"}
        if event.type != "TIMER":
            return {"RUNNING_MODAL"}
        try:
            fin = time.perf_counter() + .05
            while time.perf_counter() < fin:
                _etat["part"] = next(self.gen)
        except StopIteration as e:
            _trouve.update(self.r, sons=e.value)
            self.ferme(context)
            bpy.app.timers.register(partial(_pose, context.window), first_interval=.01)
            return {"FINISHED"}
        except Exception as e:
            self.report({"WARNING"}, str(e))
            self.ferme(context)
            return {"CANCELLED"}
        T().redraw()
        return {"RUNNING_MODAL"}

    def ferme(self, context):
        self.gen.close()
        context.window_manager.event_timer_remove(self.timer)
        _etat.clear()
        T().redraw()

    def cancel(self, context):
        tais()
        if getattr(self, "timer", None):                # rien à fermer quand on renonce dès la fenêtre des réglages
            self.ferme(context)


class AK_OT_son_net(Travail, bpy.types.Operator):
    "Retirer le bruit de fond et les grondements d'une voix, et l'amener au bon niveau. Le son d'origine n'est pas touché : on peut revenir en arrière"
    bl_idname = "nemo_kit.son_net"
    bl_label = "Nettoyer le son"
    bl_options = {"REGISTER"}                           # c'est AK_OT_son_net_pose qui change la compo, et qui s'annule

    bruit: IntProperty(name="Bruit de fond", description="Combien retirer du bruit qui ne change pas : souffle, ventilateur, ronflement. Trop fort, une voix très bruitée devient métallique : baisser", default=80, min=0, max=100, subtype="PERCENTAGE")
    grondement: BoolProperty(name="Retirer les grondements", description="Tout ce qui est plus grave qu'une voix : pas, vent, chocs sur le micro. À décocher pour une musique", default=True)
    niveau: BoolProperty(name="Mettre au bon niveau", description="Rapproche les passages faibles et forts, puis amène l'ensemble au niveau d'une voix pour le web (-16 LUFS), sans saturer", default=True)

    def demande(self, o):
        r = self.bruit, int(self.grondement), int(self.niveau)
        return r if any(r) else None, son_propre.lus(o)[1]

    def invoke(self, context, event):
        r = next(filter(None, (son_propre.lus(o)[0] for o in choisis(context))), None)
        if r:
            self.bruit, self.grondement, self.niveau = int(r[0]), bool(r[1]), bool(r[2])
        return self.ouvre(context, "Nettoyer")

    def draw(self, context):
        c = self.layout.column()
        c.prop(self, "bruit", slider=True)
        c.prop(self, "grondement")
        c.prop(self, "niveau")
        c.prop(self, "ecoute", toggle=True, icon="PLAY")


def _pose(fenetre):
    """Juste après : la compo ne change pas pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.son_net_pose.poll():
                bpy.ops.nemo_kit.son_net_pose("EXEC_DEFAULT", True)
    _trouve.clear()


class AK_OT_son_net_pose(bpy.types.Operator):
    "Donner aux calques leur son nettoyé"
    bl_idname = "nemo_kit.son_net_pose"
    bl_label = "Nettoyer le son"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_trouve) and context.scene.name == _trouve["scene"]

    def execute(self, context):
        q, s = dict(_trouve), context.scene
        _trouve.clear()
        for n, p in q["L"].items():
            o = s.objects.get(n)
            if o is not None and o.get("ak_son"):
                son_propre.donne(o, q["sons"][p], *p[1:], s) if p in q["sons"] else son_propre.rend(o, s)
        sound.settle(s)
        T().redraw()
        return {"FINISHED"}


class AK_OT_son_brut(bpy.types.Operator):
    "Remettre le son tel qu'il était avant d'être nettoyé ou réglé"
    bl_idname = "nemo_kit.son_brut"
    bl_label = "Remettre le son d'origine"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return any(son_propre.propre(o) for o in choisis(context))

    def execute(self, context):
        for o in choisis(context):
            son_propre.rend(o, context.scene)
        sound.settle(context.scene)
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def _draw():
    if _etat and comp_view(bpy.context):
        ralenti_ui.barre(_etat["part"], "Calcul du son")


def in_menu(l, context):
    L = choisis(context)
    if L:
        l.operator("nemo_kit.son_net", text="Nettoyer le son…")
        l.operator("nemo_kit.son_regle", text="Régler le son…")
    if any(son_propre.propre(o) for o in L):
        l.operator("nemo_kit.son_brut")


def line(c, o):
    """Dans les Propriétés, sous les fondus"""
    net, regle = son_propre.lus(o)
    for nom, op, mot in (("Voix", "nemo_kit.son_net", f"Nettoyée à {int(net[0])} %" if net else "Nettoyer…"), ("Timbre", "nemo_kit.son_regle", "Réglé" if regle else "Régler…")):
        v = panes.line(c, nom)
        v.operator_context = "INVOKE_DEFAULT"
        v.operator(op, text=mot)
        if son_propre.propre(o) and op == "nemo_kit.son_regle":
            v.operator("nemo_kit.son_brut", text="", icon="LOOP_BACK")


FIND = [("Nettoyer le son…", "Denoise, noise reduction, réduction du bruit, bruit de fond, souffle, ventilateur, ronflement, hiss, hum, voix, loudness, LUFS, normaliser le son", "nemo_kit.son_net", {}, 0),
        ("Remettre le son d'origine", "Denoise, annuler le nettoyage, son brut", "nemo_kit.son_brut", {}, 0)]
classes = (AK_OT_son_net, AK_OT_son_net_pose, AK_OT_son_brut)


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
    tais()
    _etat.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
