"""L'aperçu en mémoire : lire la compo. Ce qui est gardé se lit à la vraie vitesse, avec le son, sans faire avancer l'image de Blender ; ce qui manque se calcule en passant.
joue() lance ou arrête : c'est la seule fonction dont les raccourcis ont besoin."""
import time
import bpy
from . import apercu_cadre, apercu_cles, apercu_garde, apercu_image, apercu_son, apercu_tete, au_calme
from .apercu_memoire import ordre
from .units import T, in_comp

ARRET = {"SPACE", "NUMPAD_0", "ESC", "RET"}             # arrêtent la lecture, sans rien faire d'autre
PASSE = {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE", "TIMER", "TIMER_REPORT", "NONE", "WINDOW_DEACTIVATE", "LEFT_SHIFT", "RIGHT_SHIFT", "LEFT_CTRL", "RIGHT_CTRL", "LEFT_ALT", "RIGHT_ALT", "OSKEY",
         "WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM", "MOUSESMARTZOOM", "TIMER_REGION", "TIMER_AUTOSAVE", "TIMER_JOBS", "TIMER0", "TIMER1", "TIMER2"}
VERIFIE = .004                                          # secondes de relecture à chaque passage, pendant la lecture
_clic = [None]                                          # où était le clic qui vient d'arrêter la lecture
_lit = {}                                               # la lecture en cours ; vide : rien ne se lit


def en_lecture():
    """Une lecture par l'aperçu est-elle en cours ?"""
    return bool(_lit) and not _lit.get("tire")


def tete(scene):
    """Où montrer la tête de lecture : l'image que l'aperçu montre, sinon celle de la compo"""
    f = _lit.get("f")
    return scene.frame_current if f is None or _lit["scene"] != scene.session_uid else f


def image():
    """L'image que l'aperçu montre, qu'il lise ou qu'on tire la tête de lecture, ou None"""
    return _lit.get("f")


def montre_ici(region):
    """La lecture couvre-t-elle déjà cette vue ?"""
    return _lit.get("tex") is not None and _lit.get("region") == region.as_pointer()


def joue(context=None, revient=False):
    """Lance la lecture, ou l'arrête. L'aperçu lit la compo quand il le peut ; sinon (vue 3D libre, couche seule, aperçu éteint) c'est la lecture de Blender.
    revient : à l'arrêt, la tête retourne d'où elle est partie au lieu de rester sur l'image montrée"""
    c = context or bpy.context
    if _lit:
        arrete(revient)
        return {"FINISHED"}
    if any(w.screen.is_animation_playing for w in c.window_manager.windows) or not in_comp(c.scene) or not apercu_garde.actif() or not apercu_garde.vite(c.scene):
        return bpy.ops.screen.animation_play()
    return bpy.ops.nemo_kit.apercu_lit("INVOKE_DEFAULT")


def coupe():
    """Arrêt sans retour possible : fenêtre fermée, autre projet, kit éteint. Rend ce qui était emprunté, sans rien montrer"""
    L = dict(_lit)
    _lit.clear()
    apercu_tete.rend()
    apercu_cadre.DESSOUS.rend()
    apercu_garde._vie["lit"] = au_calme.apercu[0] = False
    if L.get("horloge"):
        L["horloge"].stop()
    if L.get("part"):
        try:
            L["part"].__exit__(None, None, None)
        except Exception as e:                          # la compo ou la vue n'existent déjà plus
            print("Nemo Kit, aperçu :", e)


def arrete(revient=False):
    """Demande l'arrêt ; il se fait au prochain passage de la lecture"""
    if _lit:
        _lit["fin"] = "retour" if revient else "ici"


class AK_OT_apercu_joue(bpy.types.Operator):
    "Lire la compo, ou arrêter la lecture"
    bl_idname = "nemo_kit.apercu_joue"
    bl_label = "Lire l'aperçu"

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def invoke(self, context, event):
        ou, _clic[0] = _clic[0], None
        if ou is not None and ou == (event.mouse_prev_press_x, event.mouse_prev_press_y):      # le clic qui a arrêté la lecture arrive ensuite au bouton : il ne la relance pas
            return {"FINISHED"}
        return self.execute(context)

    def execute(self, context):
        joue(context)
        return {"FINISHED"}


class AK_OT_apercu_lit(bpy.types.Operator):
    "Lecture de l'aperçu en mémoire"
    bl_idname = "nemo_kit.apercu_lit"
    bl_label = "Lecture de l'aperçu"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        s = context.scene
        apercu_garde.limite()
        p = apercu_garde.vite(s)
        apercu_cles.ombre()                             # vérifié en lisant : un départ n'attend pas
        if _lit or p is None:
            return {"CANCELLED"}
        a, b = self.portee(s, p)
        f = s.frame_current if a <= s.frame_current <= b else a
        _lit.update(scene=s.session_uid, a=a, b=b, f=f, depart=s.frame_current, tex=None, horloge=None, fin=None, sue=time.perf_counter(), montrees=0, sautees=0, calculees=0, region=p[0][2].as_pointer())
        apercu_garde._vie["lit"] = au_calme.apercu[0] = True
        self.minuteur = context.window_manager.event_timer_add(1 / 120, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def portee(self, s, p):
        """La zone de travail, ou ce que la mémoire en contient à partir de la tête"""
        a, b, n = p[2], p[3], apercu_garde.capacite(s, p[0])
        if len(set(p[1].values())) <= n:
            return a, b
        a = s.frame_current if a <= s.frame_current <= b else a
        vus, f = set(), a
        while f <= b:
            vus.add(p[1][f])
            if len(vus) > n:
                break
            f += 1
        self.report({"INFO"}, "La mémoire de l'aperçu ne tient pas toute la zone : lecture des images %d à %d" % (a, max(a, f - 1)))
        return a, max(a, f - 1)

    def modal(self, context, event):
        apercu_tete.rend()
        try:
            if _lit.get("fin") or not _lit:
                return self.finit(context, _lit.get("fin") != "retour")
            if event.type == "TIMER":
                if not self.avance(context):
                    return self.finit(context, True)
                return {"PASS_THROUGH"}
            if event.type in PASSE or event.value not in {"PRESS", "DOUBLE_CLICK"}:
                return {"PASS_THROUGH"}
            self.finit(context, event.type != "ESC")
            _clic[0] = (event.mouse_x, event.mouse_y) if event.type == "LEFTMOUSE" else None
            return {"FINISHED"} if event.type in ARRET else {"FINISHED", "PASS_THROUGH"}
        except Exception:
            self.finit(context, False)
            raise

    def avance(self, context):
        """Un pas : l'image de l'instant si tout est gardé, sinon la prochaine à calculer. False : la compo ne se lit plus ainsi"""
        s = context.scene
        if s.session_uid != _lit["scene"]:
            return False
        p = self.plan(s)
        if p is None:
            return False
        R, a, b = apercu_garde.RESERVE, _lit["a"], _lit["b"]
        _lit.update(region=p[0][2].as_pointer())
        if not all(p[1].get(f) in R for f in range(a, b + 1)):
            return self.calcule(s, p)
        if _lit["horloge"] is None:                     # tout y est : la vraie vitesse, avec le son
            self.rentre(s, p[0])
            apercu_cadre.DESSOUS.coupe(p[0][3])
            _lit["horloge"] = apercu_son.Horloge(s, a, b, _lit["f"] - a)
            _lit["tour"] = 0
        f = a + _lit["horloge"].image()
        if f != _lit["f"] or _lit["tex"] is None:
            saut = (f - _lit["f"]) % (b + 1 - a)
            _lit["sautees"] += max(0, saut - 1)
            self.montre(p, f)
        return True

    def plan(self, s):
        """Celui du départ, tant que rien n'a changé ; ce qui reste à vérifier se relit un peu à chaque passage"""
        if apercu_cles.en_cours():
            apercu_garde.plan(s, VERIFIE)
        q = apercu_image.permis(s)
        if not q:
            return None
        quoi = apercu_cles.version(), apercu_garde.zone(s), q[1], q[0][0].view_layer.name
        if _lit.get("quoi") != quoi:
            _lit["cles"] = apercu_garde.vite(s)
            _lit["quoi"] = apercu_cles.version(), *quoi[1:]
        return _lit["cles"] and (q[0], *_lit["cles"][1:])

    def montre(self, p, f):
        t = apercu_garde.RESERVE.prend(p[1][f])
        _lit.update(f=f, tex=t, montrees=_lit["montrees"] + 1)
        T().redraw()

    def calcule(self, s, p):
        """Premier passage : chaque image se montre dès qu'elle est faite, au plus à la vraie vitesse"""
        R, a, b = apercu_garde.RESERVE, _lit["a"], _lit["b"]
        if _lit["horloge"] is not None:                 # quelque chose a changé pendant la lecture
            _lit["horloge"].stop()
            _lit["horloge"] = None
            apercu_cadre.DESSOUS.rend()
        if _lit["tex"] is not None and time.perf_counter() - _lit["sue"] < s.render.fps_base / s.render.fps:
            return True
        f = _lit["f"] if _lit["tex"] is None else a + (_lit["f"] + 1 - a) % (b + 1 - a)
        _lit["sue"] = time.perf_counter()
        if p[1][f] not in R:
            if "part" not in _lit:
                _lit["part"] = apercu_image.ailleurs(s, p[0], pour="lit")
                _lit["part"].__enter__()
            R.allege(R.rangs(p[1], ordre(f, a, b)), apercu_garde.octets(s, p[0]))
            if not apercu_garde.fait(s, p[0], f, p[1][f], apercu_garde.premiers(s)):
                return False
            _lit["calculees"] += 1
        self.montre(p, f)
        return True

    def rentre(self, s, at):
        """La compo revient à l'image d'où la lecture est partie"""
        q = _lit.pop("part", None)
        if q is not None:
            q.__exit__(None, None, None)

    def finit(self, context, ici):
        s, f, bilan = context.scene, _lit.get("f"), dict(_lit)
        self.rentre(s, None)
        if bilan.get("horloge"):
            bilan["horloge"].stop()
        _lit.clear()
        apercu_cadre.DESSOUS.rend()
        apercu_garde._vie["lit"] = au_calme.apercu[0] = False
        context.window_manager.event_timer_remove(self.minuteur)
        if ici and f is not None and s.session_uid == bilan.get("scene") and s.frame_current != f:
            s.frame_set(f)
        dernier.clear()
        dernier.update({k: bilan.get(k) for k in ("montrees", "sautees", "calculees", "a", "b", "f")})
        apercu_garde.geste()
        T().redraw()
        return {"FINISHED"}

    def cancel(self, context):
        """Fenêtre fermée, autre projet"""
        coupe()


def bouton(l, context):
    """Le bouton de lecture de la timeline"""
    l.operator("nemo_kit.apercu_joue", text="", icon="PAUSE" if en_lecture() or context.screen.is_animation_playing else "PLAY", emboss=False)


dernier = {}                                            # le bilan de la dernière lecture : images montrées, sautées, calculées
classes = (AK_OT_apercu_joue, AK_OT_apercu_lit)
