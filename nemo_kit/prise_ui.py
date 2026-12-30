"""« Enregistrer une voix… » : on parle pendant que la compo se lit, et la prise devient un calque de son, calée sur l'image où l'on a commencé.
La lecture est celle de Blender, qui saute des images plutôt que de prendre du retard : la voix et l'image gardent la même heure."""
import time
from functools import partial
import bpy
from bpy.props import BoolProperty, IntProperty
from . import apercu_lecture, micro, son_propre
from .gfx import Pen, text
from .reperes import T, comp_view, in_comp
from .rulers import rgb
from .style import ACCENT, BG, DIM, TEXT, rgb as encre

ROUGE, SOURD = "FF4D4D", .004                          # sous ce niveau, on n'entend rien
GARDE = {"SPACE", "RET", "NUMPAD_ENTER"}
_etat, _trouve, _poignee = {}, {}, None                 # l'enregistrement en cours ; la prise finie, jusqu'à ce que AK_OT_voix_pose la branche


def lecture(oui):
    """Lance ou arrête la lecture de Blender"""
    if bpy.context.screen.is_animation_playing != oui:
        if oui:
            bpy.ops.screen.animation_play()
        else:
            bpy.ops.screen.animation_cancel(restore_frame=False)


class AK_OT_voix(bpy.types.Operator):
    "Enregistrer sa voix au micro pendant que la compo se lit. La prise devient un calque de son, à la bonne place"
    bl_idname = "nemo_kit.voix"
    bl_label = "Enregistrer une voix"
    bl_options = {"REGISTER"}                           # c'est AK_OT_voix_pose qui change la compo, et qui s'annule

    lit: BoolProperty(name="Lire la compo", description="La compo se lit depuis la tête de lecture, et l'enregistrement s'arrête à la fin. Décoché : on parle aussi longtemps qu'on veut", default=True)
    entend: BoolProperty(name="Entendre ses sons", description="Avec un casque : sans lui, le micro reprendrait aussi les sons de la compo", default=False)
    compte: IntProperty(name="Compte à rebours", description="Secondes avant de parler", default=3, min=0, max=10)
    nettoie: BoolProperty(name="Nettoyer la prise", description="Retire le bruit de fond et met la voix au bon niveau, dès la fin. La prise d'origine est gardée", default=False)

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and not _etat and not bpy.app.background

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=300, confirm_text="Commencer")

    def draw(self, context):
        c = self.layout.column()
        c.prop(self, "lit")
        q = c.row()
        q.enabled = self.lit
        q.prop(self, "entend")
        c.prop(self, "nettoie")
        c.prop(self, "compte")

    def execute(self, context):
        s = context.scene
        apercu_lecture.arrete()
        lecture(False)
        try:
            self.prise = micro.ecoute(bpy.app.binary_path)
        except (micro.Muet, OSError, AttributeError) as e:
            self.report({"WARNING"}, str(e) if isinstance(e, micro.Muet) else "Ce système ne laisse pas écouter le micro")
            return {"CANCELLED"}
        a, b = (s.frame_preview_start, s.frame_preview_end) if s.use_preview_range else (s.frame_start, s.frame_end)
        self.f0, self.fin = s.frame_current if a <= s.frame_current < b else a, b
        self.avant, self.scene = (s.sync_mode, s.use_audio), s.name
        self.t0 = self.tz = self.dessine = 0.0
        self.vu = self.f0
        _etat.update(quoi="ATTEND", niveau=0.0, reste=0, duree=0.0, fort=0.0)
        self.timer = context.window_manager.event_timer_add(.02, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type != "TIMER":
            if event.value == "PRESS" and event.type == "ESC":
                self.ferme(context)
                return {"CANCELLED"}
            if event.value == "PRESS" and event.type in GARDE and _etat["quoi"] == "PRISE":
                return self.garde(context, time.perf_counter())
            return {"RUNNING_MODAL"}
        if context.scene.name != self.scene:
            self.ferme(context)
            return {"CANCELLED"}
        try:
            return self.avance(context)
        except (micro.Muet, OSError) as e:
            if _etat["quoi"] == "PRISE" and self.prise.n:      # micro débranché en route : ce qui est dit est gardé
                self.report({"WARNING"}, str(e))
                return self.garde(context, time.perf_counter())
            self.report({"WARNING"}, str(e))
            self.ferme(context)
            return {"CANCELLED"}

    def avance(self, context):
        t, s = time.perf_counter(), context.scene
        ecoute = self.prise.etat() == micro.MARCHE
        if _etat["quoi"] == "ATTEND" and ecoute:
            _etat["quoi"], self.t0 = "COMPTE", t + self.compte
        if _etat["quoi"] == "COMPTE":
            _etat["reste"] = self.t0 - t
            if t >= self.t0:
                self.commence(context)
        elif _etat["quoi"] == "PRISE":
            if self.lit:
                f, n = s.frame_current, s.render.fps / s.render.fps_base
                if f < self.vu or not context.screen.is_animation_playing or t - self.t0 > (self.fin + 1 - self.f0) / n:      # la lecture est revenue au début, ou l'image a pris du retard : la fin est passée
                    return self.garde(context, min(t, self.t0 + (self.fin + 1 - self.f0) / n))
                self.vu, self.t0 = f, min(self.t0, t - (f - self.f0) / n)      # l'image arrive toujours un peu tard : la moins en retard dit quand la lecture a commencé
            _etat["duree"] = t - self.t0
        if t - self.dessine > .08:                      # douze fois par seconde : la lecture de la compo passe avant
            v = self.prise.niveau()
            _etat["niveau"], self.dessine = max(v, _etat["niveau"] * .6), t
            _etat["fort"] = max(_etat["fort"], v)
            T().redraw() if _etat["quoi"] != "PRISE" else _redessine()
        return {"RUNNING_MODAL"}

    def commence(self, context):
        s = context.scene
        _etat.update(quoi="PRISE", fort=0.0)
        if self.lit:
            s.frame_set(self.f0)
            s.sync_mode, s.use_audio = "FRAME_DROP", self.entend
            lecture(True)
        self.t0 = time.perf_counter()

    def garde(self, context, t):
        """La prise s'arrête à cet instant, et devient un calque"""
        a, b = self.prise.place(self.t0), self.prise.place(t)
        x = self.ferme(context)[round(a * micro.RATE):round(b * micro.RATE)]
        if len(x) < micro.RATE // 10:
            self.report({"INFO"}, "Prise trop courte : rien n'est gardé")
            return {"CANCELLED"}
        try:
            p = son_propre.nouveau("Voix")
            micro.ecrit(p, x)
        except OSError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        _trouve.update(scene=self.scene, p=p, f=self.f0, nettoie=self.nettoie)
        bpy.app.timers.register(partial(_pose, context.window), first_interval=.01)
        return {"FINISHED"}

    def ferme(self, context):
        """Rend le micro et la compo comme ils étaient → ce qui a été entendu"""
        s = bpy.data.scenes.get(self.scene)
        if _etat.get("quoi") == "PRISE" and self.lit:
            lecture(False)
        if s:
            s.sync_mode, s.use_audio = self.avant
            if context.scene == s:
                s.frame_set(self.f0)
        x = self.prise.coupe()
        context.window_manager.event_timer_remove(self.timer)
        _etat.clear()
        T().redraw()
        return x

    def cancel(self, context):
        if getattr(self, "timer", None):                # fenêtre fermée, autre projet : le micro ne reste pas ouvert
            self.prise.coupe()
            _etat.clear()


def _pose(fenetre):
    """Juste après : la compo ne change pas pendant qu'un opérateur modal tourne encore"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.voix_pose.poll():
                bpy.ops.nemo_kit.voix_pose("EXEC_DEFAULT", True)
    _trouve.clear()


class AK_OT_voix_pose(bpy.types.Operator):
    "Faire un calque de la prise"
    bl_idname = "nemo_kit.voix_pose"
    bl_label = "Enregistrer une voix"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_trouve) and context.mode == "OBJECT" and context.scene.name == _trouve["scene"]

    def execute(self, context):
        q = dict(_trouve)
        _trouve.clear()
        o = son_propre.pose(context, q["p"], q["f"])
        T().pick(context, [o])
        if q["nettoie"]:
            bpy.ops.nemo_kit.son_net("EXEC_DEFAULT")
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def _redessine():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                a.tag_redraw()


def _draw():
    if not _etat or not comp_view(bpy.context):
        return
    r, px, p, q = bpy.context.region, T().px, Pen(), _etat["quoi"]
    w, h = px(420), px(64)
    x, y = (r.width - w) / 2, px(24)
    p.rect(x, y, x + w, y + h, rgb(BG), px(10), rgb(DIM, .35), 1)
    p.rect(x + px(16), y + px(12), x + w - px(16), y + px(17), rgb(DIM, .3), px(2))
    p.rect(x + px(16), y + px(12), x + px(16) + (w - px(32)) * max(.01, _etat["niveau"] ** .5), y + px(17), rgb(ROUGE if _etat["niveau"] > .97 else ACCENT), px(2))
    if q == "PRISE":
        p.rect(x + px(16), y + px(36), x + px(26), y + px(46), rgb(ROUGE), px(5))
    cx, cy = r.width / 2, r.height / 2
    if q == "COMPTE":
        p.rect(cx - px(80), cy - px(80), cx + px(80), cy + px(80), rgb(BG), px(24))
    p.flush()
    n = _etat["duree"]
    titre = "En attente du micro…" if q == "ATTEND" else f"Parler dans {max(1, int(_etat['reste'] + .999))}" if q == "COMPTE" else f"{int(n) // 60}:{int(n) % 60:02d}"
    sourd = q == "PRISE" and n > 2 and _etat["fort"] < SOURD
    text(x + px(34 if q == "PRISE" else 16), y + px(36), titre, px(13), encre(TEXT))
    text(x + w - px(16), y + px(36), "On n'entend rien : est-ce le bon micro ?" if sourd else "Espace : garder  ·  Échap : jeter" if q == "PRISE" else "Échap : arrêter", px(11), encre(DIM), right=True)
    if q == "COMPTE":
        text(cx, cy - px(36), str(max(1, int(_etat["reste"] + .999))), px(100), encre(TEXT), center=True)


def in_menu(l):
    l.operator("nemo_kit.voix", text="Voix au micro…", icon="REC")


FIND = [("Enregistrer une voix…", "Voice over, voice-over, narration, micro, microphone, record audio, enregistrer un son, doublage, voix off, commentaire", "nemo_kit.voix", {}, 0)]
classes = (AK_OT_voix, AK_OT_voix_pose)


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
    _etat.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
