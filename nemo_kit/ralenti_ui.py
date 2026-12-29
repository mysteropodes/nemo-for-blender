"""« Ralenti fluide… » : la fenêtre où on le règle, la barre d'avancement pendant que les images se fabriquent, puis la pose dans la compo (ralenti.py)"""
import math
import shutil
from functools import partial
import bpy
from bpy.props import EnumProperty, FloatProperty
from . import ralenti, son_ralenti
from .film import Echec
from .gfx import Pen, text
from .reperes import T, comp_view, in_comp, partout
from .rulers import rgb
from .style import ACCENT, BG, DIM, TEXT, rgb as encre
from .temps_video import adopt, source

IMAGES = [("FLUIDE", "Fabriquées", "Chaque image qui manque est dessinée en suivant le mouvement, entre les deux vraies"),
          ("MELANGE", "Mélangées", "Chaque image qui manque est un fondu des deux vraies. Plus rapide, et plus sûr quand tout bouge dans tous les sens"),
          ("AUCUNE", "Celles de la vidéo", "Répéter les vraies images. Remet la vidéo d'origine si elle avait été ralentie ici")]
SONS = [("VOIX", "Garde sa hauteur", "Le son ralentit avec l'image, et les voix restent naturelles"),
        ("BANDE", "Devient plus grave", "Le son ralentit avec l'image comme une bande qu'on freine"),
        ("MUET", "Se tait", "Pas de son tant que la vitesse n'est pas normale")]
_etat, _trouve, _poignee = {}, {}, None                 # le calcul en cours ; la suite finie, jusqu'à ce que AK_OT_ralenti_pose la branche


def _redessine():
    for a in partout(bpy.context):
        if a.type == "VIEW_3D":
            a.tag_redraw()


class AK_OT_ralenti(bpy.types.Operator):
    "Ralentir une vidéo sans saccade, avec son son : les images qui manquent sont fabriquées entre les vraies. Avec un remappage temporel, la vidéo suit ses clés"
    bl_idname = "nemo_kit.ralenti"
    bl_label = "Ralenti fluide"
    bl_options = {"REGISTER"}                           # c'est AK_OT_ralenti_pose qui change la compo, et qui s'annule

    v: FloatProperty(name="Vitesse", description="50 % : deux fois plus lent, donc deux fois plus long", default=50, min=1, max=400, soft_min=5, soft_max=100, subtype="PERCENTAGE", precision=1)
    images: EnumProperty(name="Images", description="Ce qu'on voit entre deux vraies images", items=IMAGES)
    flou: FloatProperty(name="Flou de mouvement", description="Ajouter à la vidéo le flou d'un obturateur ouvert plus longtemps, d'après ce qui bouge dans l'image. 0 : aucun ; 180° : celui du cinéma ; 360° : ouvert tout le temps", default=0, min=0, max=720, soft_max=360, precision=0, options={"SKIP_SAVE"})
    son: EnumProperty(name="Son", description="Ce que devient le son de la vidéo", items=SONS)

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and not _etat and not bpy.app.background and source(context.object) is not None

    def invoke(self, context, event):
        src = source(context.object)
        adopt(src, context.scene)
        v = ralenti.vitesse(src)
        depuis_flou = self.flou > 0                     # ouverte par « Flou de mouvement d'une vidéo » : la vitesse ne change pas
        self.v = 50 if abs(v - 100) < .01 and not depuis_flou else v
        self.flou = src.get(ralenti.FLOU, self.flou)
        self.son = {0: "MUET", 2: "BANDE"}.get(src.get(son_ralenti.SUIT), "VOIX")
        return context.window_manager.invoke_props_dialog(self, width=320, **({"title": "Flou de mouvement d'une vidéo", "confirm_text": "Ajouter"} if depuis_flou else {"confirm_text": "Ralentir"}))

    def draw(self, context):
        l, src = self.layout, source(context.object)
        l.use_property_split, l.use_property_decorate = True, False
        if src is None:
            return
        if "ak_remap" in src:
            l.label(text="La vitesse est celle du remappage temporel")
        else:
            l.prop(self, "v")
        l.prop(self, "images")
        if self.images == "FLUIDE":
            l.prop(self, "flou", text="Flou de mouvement (°)")
        if src.get("ak_son"):
            l.prop(self, "son")
        plan = self.plan(src, context.scene)
        if plan:
            l.label(text=f"{ralenti.combien(src, plan, self.ajoute())} images à fabriquer")

    def ajoute(self):
        return self.flou if self.images == "FLUIDE" else 0

    def plan(self, src, scene):
        return ralenti.prevoit(src, scene, self.v, self.ajoute()) if self.images != "AUCUNE" else None

    def execute(self, context):
        src, s = source(context.object), context.scene
        r = dict(scene=s.name, o=context.object.name, v=self.v, son={"VOIX": 1, "BANDE": 2, "MUET": 0}[self.son], q=None, flou=self.ajoute())
        try:
            plan = self.plan(src, s)
            if plan is None:                            # rien à fabriquer : à cette vitesse, chaque image de la compo tombe sur une vraie
                _trouve.update(r)
                bpy.app.timers.register(partial(_pose, context.window), first_interval=.01)
                return {"FINISHED"}
            self.f = ralenti.Fabrique(src, s, plan, self.images == "MELANGE", self.ajoute(), self.v)
        except (Echec, OSError, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        self.r, self.gen = r, self.f.etapes()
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
            _etat["part"] = next(self.gen)
        except StopIteration:
            _trouve.update(self.r, q=self.f.suite(), d=self.f.d)
            self.ferme(context, True)
            bpy.app.timers.register(partial(_pose, context.window), first_interval=.01)
            return {"FINISHED"}
        except (Echec, OSError, RuntimeError) as e:
            self.report({"WARNING"}, str(e))
            self.ferme(context)
            return {"CANCELLED"}
        except Exception:
            self.ferme(context)
            raise
        _redessine()
        return {"RUNNING_MODAL"}

    def ferme(self, context, garde=False):
        self.gen.close()
        self.f.ferme(garde)
        context.window_manager.event_timer_remove(self.timer)
        _etat.clear()
        _redessine()

    def cancel(self, context):
        if getattr(self, "gen", None):                  # rien à fermer quand on renonce dès la fenêtre des réglages
            self.ferme(context)


def _pose(fenetre):
    """Juste après : la compo ne change pas pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.ralenti_pose.poll():
                bpy.ops.nemo_kit.ralenti_pose("EXEC_DEFAULT", True)
    if _trouve:                                         # la compo a changé entre-temps : ces images, écrites ici, ne servent à personne
        if "d" in _trouve:
            shutil.rmtree(_trouve["d"], ignore_errors=True)
        _trouve.clear()


class AK_OT_ralenti_pose(bpy.types.Operator):
    "Donner au calque sa nouvelle vitesse, ses images et son son"
    bl_idname = "nemo_kit.ralenti_pose"
    bl_label = "Ralenti fluide"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_trouve) and context.mode == "OBJECT" and context.scene.name == _trouve["scene"] and _trouve["o"] in context.scene.objects

    def execute(self, context):
        q = dict(_trouve)
        _trouve.clear()
        ralenti.applique(context, context.scene.objects[q["o"]], q["v"], q["son"], q["q"], q["flou"])
        _redessine()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def _draw():
    if _etat and comp_view(bpy.context):
        barre(_etat["part"], "Fabrication des images")


def barre(k, titre):
    """L'avancement d'un travail qui retient la compo, en bas de la vue"""
    r, px, p = bpy.context.region, T().px, Pen()
    w, h = px(340), px(52)
    x, y = (r.width - w) / 2, px(24)
    p.rect(x, y, x + w, y + h, rgb(BG), px(10), rgb(DIM, .35), 1)
    p.rect(x + px(16), y + px(12), x + w - px(16), y + px(16), rgb(DIM, .3), px(2))
    p.rect(x + px(16), y + px(12), x + px(16) + (w - px(32)) * max(k, .01), y + px(16), rgb(ACCENT), px(2))
    p.flush()
    text(x + px(16), y + px(28), titre, px(12), encre(TEXT))
    text(x + w - px(16), y + px(28), f"{math.floor(k * 100)} %  ·  Échap : arrêter", px(11), encre(DIM), right=True)


FIND = [("Ralenti fluide…", "slow motion, ralentir une vidéo, frame blending, pixel motion, interpolation d'images, flux optique, vitesse, time warp", "nemo_kit.ralenti", {}, 0),
        ("Flou de mouvement d'une vidéo…", "pixel motion blur, force motion blur, motion blur vidéo filmée, traînée, obturateur, shutter", "nemo_kit.ralenti", {"flou": 180.0}, 0)]


def register():
    global _poignee
    bpy.utils.register_class(AK_OT_ralenti)
    bpy.utils.register_class(AK_OT_ralenti_pose)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _etat.clear()
    bpy.utils.unregister_class(AK_OT_ralenti_pose)
    bpy.utils.unregister_class(AK_OT_ralenti)
