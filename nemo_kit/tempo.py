"""Le tempo de la compo : ses réglages, ses temps en images, l'accroche, les marqueurs posés à chaque mesure, et le tempo lu dans un calque son"""
import bpy
from bpy.props import BoolProperty, FloatProperty, IntProperty
from . import marques, tempo_calcul as calc
from .reperes import T

LAID = "ak_tempo_poses"                                 # marqueurs posés d'ici : nom → image, pour les refaire sans toucher aux autres
SURE, MAYBE = .5, .28                                   # confiance : sûr, à vérifier à l'oreille ; dessous, on ne propose rien


def redraw(_s=None, _c=None):
    if T():
        T().redraw()


PROPS = dict(
    ak_tempo_on=BoolProperty(name="Montrer le tempo", description="Dessine les temps et les mesures dans la timeline", update=redraw),
    ak_tempo_snap=BoolProperty(name="Accrocher au tempo", description="Les clés, les bords des calques et la tête de lecture s'accrochent aux temps quand on les tire", default=True, update=redraw),
    ak_tempo=FloatProperty(name="Tempo", description="Nombre de temps par minute", default=120, min=20, max=400, precision=2, step=100, update=redraw),
    ak_tempo_bar=IntProperty(name="Temps par mesure", default=4, min=1, max=16, update=redraw),
    ak_tempo_shift=FloatProperty(name="Premier temps", description="Secondes entre le début de la composition et le premier temps de la première mesure", default=0, precision=3, step=1, soft_min=-10, soft_max=60, update=redraw))


def rate(scene):
    """(tempo, images par seconde, première image, décalage) : ce que tempo_calcul attend"""
    return scene.ak_tempo, scene.render.fps / scene.render.fps_base, scene.frame_start, scene.ak_tempo_shift


def holds(scene):
    """Le tempo est-il montré, et accroche-t-il ?"""
    return scene.ak_tempo_on and scene.ak_tempo_snap


def near(scene, f):
    return calc.nearest(f, *rate(scene))


def bars(scene, a, b, every):
    """[(numéro du temps, image entière)] de a à b, tous les « every » temps"""
    out = []
    for k, f in calc.beats(a - .5, b + .5, *rate(scene), every):
        f = round(f)
        if a <= f <= b and (not out or out[-1][1] != f):
            out.append((k, f))
    return out


def called(scene, k):
    m, r = divmod(k, scene.ak_tempo_bar)
    return f"Mesure {m + 1}" if r == 0 else f"Mesure {m + 1}, temps {r + 1}"


def lay(scene, every, a, b):
    """Pose un marqueur à chaque pas entre a et b. Ceux posés avant d'ici et restés en place sont refaits ; les autres marqueurs ne bougent pas"""
    M, old, was = scene.timeline_markers, dict(scene.get(LAID, {})), {}
    for m in [m for m in M if old.get(m.name) == m.frame]:
        c = marques.tint(scene, m)
        if c is not None:
            was[m.name] = c
        M.remove(m)
    marques.sweep(scene)
    taken, new = {m.frame for m in M}, {}
    for k, f in bars(scene, a, b, every):
        if f in taken:
            continue
        m = M.new(marques.named(scene, called(scene, k)), frame=f)
        m.select = False
        marques.give(scene, m, was.get(m.name))
        new[m.name] = f
    if new:
        scene[LAID] = new
    elif LAID in scene:
        del scene[LAID]
    return len(new)


# ---------------------------------------------------------------- d'après le son
def source(context):
    """Le calque son à écouter : celui qui est choisi, sinon le plus long"""
    t, s = T(), context.scene
    L = [o for o in t.picked_layers(context) if o.get("ak_son")] or [o for o in s.objects if o and o.get("ak_son")]
    return max(L, key=lambda o: t.span_of(o, s)[1] - t.span_of(o, s)[0], default=None)


def listen(context, o):
    """→ (tempo, décalage dans la compo en secondes, confiance), ou None"""
    import aud
    import numpy as np
    s = context.scene
    snd = aud.Sound(bpy.path.abspath(o["ak_son"]))
    hz = snd.specs[0]
    d = np.asarray(snd.limit(0, 150).data(), np.float32)
    q = calc.find(d.reshape(len(d), -1).mean(1), hz, s.ak_tempo_bar)
    if q is None:
        return None
    bpm, at, sure = q
    bar = 60 / bpm * s.ak_tempo_bar
    at += (o.get("ak_start", s.frame_start) - s.frame_start) / rate(s)[1]
    return bpm, at % bar, sure


def register():
    for k, p in PROPS.items():
        setattr(bpy.types.Scene, k, p)


def unregister():
    for k in PROPS:
        delattr(bpy.types.Scene, k)
