"""Le temps d'un rendu, une valeur tenue par une expression arrive à l'heure. Blender calcule un calque sur plusieurs fils : quand un pilote bouge ce calque et
qu'un autre tient son opacité ou un réglage d'effet, il lui arrive de recopier le calque après avoir calculé la valeur, qui reste alors celle de l'image d'avant.
Un pilote sur « caché au rendu » lui fait faire la copie plus tôt, et plus rien ne se perd. Il dit ce que la timeline dit déjà, et repart avec le rendu.
Un film rendu par tranches (fusion.py) en a besoin pour tout calque qui a une durée : Blender n'y avance que les scènes de passage, un calque caché au départ
resterait absent du film. Le montrer depuis le fil du rendu fait tomber Blender."""
import threading
import bpy
from . import dossier, jeu, tl_natif, tl_vue
from .film_marques import films
from .fusion_ordre import wanted
from .reperes import backstage
from .temps_lecture import sources

MARK, PATH = "ak_retard", "hide_render"


def concerne(o):
    """Un pilote y tient une de nos valeurs, et rien ne tient encore sa visibilité"""
    ad = o.animation_data
    return ad is not None and any(d.data_path.startswith('["') for d in ad.drivers) and jeu.VIEW not in o and not tl_natif.busy(o, PATH)


def _chemin(o):
    """Un dessin d'un jeu a déjà ses pilotes : on leur dit ce qu'en veut la timeline"""
    return f'["{jeu.PRINT}"]' if jeu.VIEW in o else PATH


def _passe(o):
    """Un calque ordinaire dont rien ne tient encore la visibilité. Un calque d'effets suit déjà ses nœuds"""
    return not o.get("ak_adjust") and (not dossier.is_ctl(o) or dossier.LOW in o) and not tl_natif.busy(o, _chemin(o))


def _cache(o):
    """Caché au rendu par quelqu'un d'autre que la timeline ?"""
    n = o.get(tl_vue.HID, 0)
    return o.hide_render and not (n & tl_vue.MARK and n & tl_vue.RENDER)


def pose():
    """Avant un rendu, jamais pendant : ajouter un pilote dans le fil du rendu ferait tomber Blender"""
    if threading.current_thread() is not threading.main_thread():
        return
    now, done = bpy.context.scene, set()
    for s in sorted((s for s in bpy.data.scenes if s.library is None and not backstage(s)), key=lambda s: s != now):
        tranches = wanted(s) or bool(films(s))
        L = [o for o in s.objects if o and o not in done and not o.library and not o.override_library and (concerne(o) or tranches and _passe(o)) and (jeu.VIEW in o or not _cache(o))]
        if not L:
            continue
        say, src = tl_vue.judge(s), sources(s)
        B = tl_natif.cadre(s, src)
        for o in L:
            done.add(o)
            on, own, held = (True, None, None) if dossier.is_ctl(o) and dossier.LOW not in o or o.get("ak_adjust") else tl_natif.bornes(o, say, src, B)
            if not on or o in say.guides:               # il ne se rend pas
                continue
            if own or held:
                tl_natif.pilote(o, _chemin(o), own, held)
            elif not concerne(o) and not (o.get(jeu.PRINT) if jeu.VIEW in o else o.hide_render):       # là d'un bout à l'autre ; caché quand même si la tête de lecture est hors de la compo
                continue
            else:
                d = o.driver_add(_chemin(o)).driver
                d.type, d.expression = "SCRIPTED", "0.0"
            o[MARK] = 1


def leve():
    """Retire ce que pose() a mis, et rien d'autre"""
    for o in bpy.data.objects:
        if MARK in o and not o.library:
            o.driver_remove(_chemin(o))
            del o[MARK]
            if jeu.VIEW in o:
                jeu.libre(o)
            elif tl_vue.HID in o:                         # le pilote a pu cacher le calque avant que la timeline ne regarde : c'est elle qui le cache
                o[tl_vue.HID] |= tl_vue.RENDER
            else:
                o.hide_render = False


@bpy.app.handlers.persistent
def _avant(*_a):
    pose()


@bpy.app.handlers.persistent
def _apres(*_a):
    def fin():
        if bpy.app.is_job_running("RENDER"):
            return .5
        leve()
        for s in bpy.data.scenes:
            if s.library is None and not backstage(s):
                tl_vue.refresh_visibility(s)
    leve() if bpy.app.background else bpy.app.timers.register(fin, first_interval=.04)      # hors du fil du rendu


@bpy.app.handlers.persistent
def _ouvert(*_a):
    leve()


@bpy.app.handlers.persistent
def _image(scene, dg=None):
    """Dans la vue, il n'y a pas de rendu à préparer : on compare, et le calque resté à l'image d'avant se recalcule. Blender refait un tour après nous si on le lui demande"""
    if dg is None or dg.mode != "VIEWPORT" or bpy.app.is_job_running("RENDER"):
        return
    f = scene.frame_current_final
    for o in scene.objects:
        ad = o.animation_data
        if ad is None or o.library or not len(ad.drivers):
            continue
        e, tard = None, False
        for d in ad.drivers:
            p = d.data_path
            if p[:2] != '["' or p[-2:] != '"]' or d.mute:
                continue
            k, i = p[2:-2], d.array_index
            e = e or o.evaluated_get(dg)
            a, b = _nombre(o.get(k), i), _nombre(e.get(k), i)
            if a is None or b is None:
                continue
            v = d.evaluate(f) if d.driver.type == "SCRIPTED" and d.driver.expression == "frame" and len(d.keyframe_points) else a        # une expression du kit : sa valeur à chaque image est dans la courbe
            if abs(v - a) > 1e-4 * max(1, abs(v)):      # même l'original a gardé l'ancienne : écrite d'avance, une copie en retard ne se voit plus
                _ecrit(o, k, i, v)
                tard = True
            tard |= abs(v - b) > 1e-4 * max(1, abs(v))
        if tard:
            o.update_tag()


def _nombre(x, i):
    if hasattr(x, "__len__") and not isinstance(x, str):
        x = x[i] if i < len(x) else None
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _ecrit(o, k, i, v):
    x = o[k]
    if hasattr(x, "__len__"):
        x[i] = type(x[i])(v)
    else:
        o[k] = type(x)(v)


HOOKS = (("render_init", _avant), ("render_complete", _apres), ("render_cancel", _apres), ("load_post", _ouvert), ("frame_change_post", _image))


def register():
    for k, f in HOOKS:
        getattr(bpy.app.handlers, k).insert(0, f)


def unregister():
    for k, f in HOOKS:
        L = getattr(bpy.app.handlers, k)
        if f in L:
            L.remove(f)
    leve()
