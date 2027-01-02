"""L'aperçu en mémoire : tirer la tête de lecture. Au-dessus des images gardées, la vue les montre et rien ne se recalcule ; ailleurs, l'image se calcule comme pour la barre verte, se montre, et reste gardée. Au lâcher, la compo rejoint l'image choisie."""
import bpy
from . import apercu_cadre, apercu_cles, apercu_garde, apercu_image, apercu_lecture, apercu_tete, tete_butee, voir
from .apercu_memoire import ordre
from .tempo import holds
from .tl_tete import nearest
from .units import T, in_comp, in_timeline

FIN = {"RELEASE": {"LEFTMOUSE", "MIDDLEMOUSE"}, "PRESS": {"ESC", "RIGHTMOUSE", "RET"}}       # lâcher garde l'image choisie, Échap et le clic droit rendent celle d'avant
BUDGET = .02                                            # secondes pour relire la compo, à chaque pas : au-delà, la main reprend, et la suite se lit au pas d'après


def possible(context):
    """Les images gardées peuvent-elles servir pour ce geste ? Sinon c'est celui de Blender : son écouté en tirant, aimant de Blender, pelure à voir, rien de gardé"""
    s = context.scene
    if apercu_lecture._lit or not in_comp(s) or not apercu_garde.actif() or any(w.screen.is_animation_playing for w in context.window_manager.windows):
        return False
    if s.use_audio_scrub or s.tool_settings.use_snap_playhead or s.show_subframe or s.ak_2d and (s.ak_onion or context.mode != "OBJECT"):
        return False
    return bool(apercu_image.permis(s) and (apercu_garde.pretes(s) or apercu_garde.su(s)))


def redessine(s):
    """La timeline, la vue, et les viewers en plus qui montrent cette compo : ils peignent la même image gardée"""
    T().redraw()
    for k, _w, a, _r in voir.zones():
        if voir.compo(k) == s:
            a.tag_redraw()


class AK_OT_head_apercu(bpy.types.Operator):
    "Tirer la tête de lecture. Maj : elle s'accroche aux clés, aux bords des calques, aux marqueurs et à la zone de travail"
    bl_idname, bl_label = "nemo_kit.head_apercu", "Tête de lecture"
    bl_options = {"INTERNAL", "BLOCKING", "GRAB_CURSOR_X"}

    @classmethod
    def poll(cls, context):
        return in_timeline(context) and context.region.type == "WINDOW"

    def invoke(self, context, event):
        if not possible(context):
            return {"CANCELLED"}
        s = context.scene
        self.depart = self.f = s.frame_current
        self.sur = self.su = apercu_garde.su(s)             # rien n'a été signalé : ce que la barre dit prêt se montre tout de suite, et la relecture attend le lâcher
        self.attend, self.part = False, None
        apercu_lecture._lit.update(scene=s.session_uid, tire=True, tex=None, f=None, region=0)
        self.minuteur = context.window_manager.event_timer_add(BUDGET, window=context.window)
        context.window_manager.modal_handler_add(self)
        self.va(context, self.vise(context, event))
        return {"RUNNING_MODAL"}

    def vise(self, context, event):
        """L'image sous la souris, avec les mêmes aimants que d'habitude"""
        s = context.scene
        if not s.ak_2d and (event.shift or holds(s)):
            f = nearest(context, event.mouse_region_x, event.shift)
        else:
            f = round(context.region.view2d.region_to_view(event.mouse_region_x, 0)[0])
        return tete_butee.tient(s, f)

    def plan(self, s):
        """Ce qui est gardé. Une image calculée en route fait tout relire : en attendant, ce qu'on savait depuis l'appui reste vrai, le geste ne change pas la compo.
        À l'appui, on ne sait peut-être rien encore : la tête suit déjà la souris, et l'image vient dès que la compo est relue"""
        if self.sur:
            return self.sur
        p = apercu_garde.plan(s, BUDGET)
        fini = bool(p) or not apercu_cles.en_cours()
        if fini:
            self.su = p
        self.attend = not fini and self.su is None
        return self.su

    def va(self, context, f):
        """Montre l'image f : gardée, elle s'affiche aussitôt ; sinon la compo y va"""
        s, L, self.f = context.scene, apercu_lecture._lit, f
        p = self.plan(s)
        k = p and p[1].get(f)
        if self.attend:
            apercu_garde._vie["lit"] = True
            L.update(f=f, tex=None, region=0)
        elif k in apercu_garde.RESERVE:
            apercu_garde._vie["lit"] = True
            apercu_cadre.DESSOUS.coupe(p[0][3])
            L.update(f=f, tex=apercu_garde.RESERVE.prend(k), region=p[0][2].as_pointer())
        elif not (k and self.calcule(s, p, f)):
            self.rend()
            if s.frame_current != f:
                s.frame_set(f)
        redessine(s)

    def calcule(self, s, p, f):
        """Une image qui manque : par le plus rapide, et gardée pour quand la main repassera. La compo reste ouverte d'un pas à l'autre. False : pas possible, Blender la montrera"""
        R, k = apercu_garde.RESERVE, p[1][f]
        if self.part is None:
            self.part = apercu_image.ailleurs(s, p[0])
            self.part.__enter__()
        R.allege(R.rangs(p[1], ordre(f, p[2], p[3])), apercu_garde.octets(s, p[0]))
        if not apercu_garde.fait(s, p[0], f, k, apercu_garde.premiers(s)):
            return False
        apercu_garde._vie["lit"] = True
        apercu_cadre.DESSOUS.coupe(p[0][3])
        apercu_lecture._lit.update(f=f, tex=R.prend(k), region=p[0][2].as_pointer())
        return True

    def referme(self):
        """La compo revient à l'image d'où elle était partie"""
        q, self.part = self.part, None
        if q is not None:
            q.__exit__(None, None, None)
            apercu_cles.revient()

    def rend(self):
        """La vue redevient celle de Blender"""
        self.referme()
        apercu_lecture._lit.update(f=None, tex=None, region=0)
        apercu_cadre.DESSOUS.rend()
        apercu_garde._vie["lit"] = False

    def modal(self, context, event):
        apercu_tete.rend()
        L = apercu_lecture._lit
        if L.get("scene") != context.scene.session_uid or not L.get("tire"):       # un autre projet, une autre compo : il n'y a plus rien à rejoindre
            self.cancel(context)
            return {"CANCELLED"}
        try:
            if event.type in FIN.get(event.value, ()):
                return self.finit(context, event.value == "RELEASE")
            if event.type == "TIMER":
                if self.attend:
                    self.va(context, self.f)
                return {"PASS_THROUGH"}
            if event.type in {"MOUSEMOVE", "LEFT_SHIFT", "RIGHT_SHIFT"}:
                f = self.vise(context, event)
                if f != self.f:
                    self.va(context, f)
        except Exception:
            self.cancel(context)
            raise
        return {"RUNNING_MODAL"}

    def finit(self, context, ici):
        s = context.scene
        self.referme()
        if ici and not s.frame_current == self.depart == self.f:      # lâchée d'où elle était partie : rien à changer, et Blender ne dit pas tout refait
            bpy.ops.anim.change_frame("EXEC_DEFAULT", True, frame=self.f)      # par Blender : un seul Annuler pour le geste
        elif not ici and s.frame_current != self.depart:
            s.frame_set(self.depart)
        apercu_cles.revient()                           # ce que Blender signale maintenant vient de là
        self.cancel(context)
        return {"FINISHED" if ici else "CANCELLED"}

    def cancel(self, context):
        if self.minuteur:
            context.window_manager.event_timer_remove(self.minuteur)
            self.minuteur = None
        try:
            self.referme()
        except Exception as e:                          # un autre projet : la compo n'existe déjà plus
            print("Nemo Kit, aperçu :", e)
        if apercu_lecture._lit.get("tire"):
            self.rend()
            apercu_lecture._lit.clear()
        apercu_garde.geste()
        redessine(context.scene)


def register():
    bpy.utils.register_class(AK_OT_head_apercu)


def unregister():
    bpy.utils.unregister_class(AK_OT_head_apercu)
