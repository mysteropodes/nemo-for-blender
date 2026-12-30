"""Le son nettoyé ou réglé d'un calque : un nouveau fichier prend la place du sien, qui reste noté à côté. On peut donc changer d'avis, ou revenir en arrière.
Le projet lit ce fichier comme n'importe quel son : il s'entend et se rend pareil sans l'extension."""
import os
import bpy
from . import footage, machine, micro, son_regle, sound
from .reperes import T

BRUT, NET, REGLE = "ak_brut", "ak_net", "ak_regle"     # sur le calque : son vrai son, un élément du projet, que Blender suit quand les fichiers bougent ; [bruit en %, grondements, niveau] ; les réglages, dans l'ordre de son_regle.CLES
NOM = "Voix"                                            # le dossier des sons faits par le kit


def dossier():
    """À côté du projet ; sinon dans les Documents : une voix enregistrée est à la personne, elle ne se range pas avec les réglages du kit"""
    libre = os.path.join(machine.documents(), "Nemo Kit", NOM)
    for d in (os.path.join(os.path.dirname(bpy.data.filepath), NOM) if bpy.data.filepath else libre, libre):
        try:
            os.makedirs(d, exist_ok=True)
            if os.access(d, os.W_OK):
                return d
        except OSError:                                 # projet dans un dossier protégé
            pass
    raise OSError(f"Impossible d'écrire dans {machine.short(libre)}")


def nouveau(nom, de=""):
    """Un fichier qui n'existe pas encore : aucun n'est jamais réécrit, l'annulation doit retrouver celui d'avant.
    de : le son d'où il vient. S'il est dans le dossier provisoire de Blender (la voix d'exemple d'une leçon), l'autre y reste aussi"""
    t = os.path.dirname(os.path.abspath(de)) if de else ""
    d, i = t if t and os.path.realpath(t) == os.path.realpath(bpy.app.tempdir) else dossier(), 1
    while os.path.exists(p := os.path.join(d, f"{nom}{f' {i}' if i > 1 else ''}.wav")):
        i += 1
    return p


def vrai(o):
    """Le fichier du son d'origine"""
    s = o.get(BRUT)
    return bpy.path.abspath(s.filepath, library=s.library) if isinstance(s, bpy.types.Sound) else bpy.path.abspath(o["ak_son"])


def propre(o):
    return isinstance(o.get(BRUT), bpy.types.Sound)


def lit(p):
    """(échantillons × voies, échantillons par seconde)"""
    import aud
    import numpy as np
    s = aud.Sound(p)
    d = np.asarray(s.data(), np.float32)
    return d.reshape(len(d), -1), int(s.specs[0])


def lus(o):
    """(nettoyage, réglages) notés sur ce calque, None pour chacun s'il n'y en a pas"""
    return tuple(tuple(o[k]) if k in o else None for k in (NET, REGLE))


def fabrique(p, net, regle):
    """Le son p, nettoyé et réglé, dans son propre fichier. Générateur : l'avancement, puis le fichier"""
    x, rate = lit(p)
    x = yield from son_regle.tout(x, rate, net, regle)
    q = nouveau(os.path.splitext(os.path.basename(p))[0] + (" - réglé" if regle else " - nettoyé"), p)
    micro.ecrit(q, x, rate)
    return q


def _change(o, p, scene):
    """Un calque qui finissait avec son son finit avec le nouveau : une réverbération s'entend jusqu'au bout"""
    a, b = T().span_of(o, scene)
    x = scene.sequence_editor and scene.sequence_editor.strips_all.get(o.get("ak_sid") or "")
    colle = sound.pure(o) and x and b == round(o["ak_start"]) + max(1, round(x.content_duration)) - 1
    o["ak_son"] = p
    footage.refresh(o)
    sound.settle(scene)
    x = scene.sequence_editor and scene.sequence_editor.strips_all.get(o.get("ak_sid") or "")
    fin = round(o["ak_start"]) + max(1, round(x.content_duration)) - 1 if colle and x else b
    if fin != b:
        T().give_span(o, scene)
        T().set_span(o, a, max(a, fin))
        sound.settle(scene)


def donne(o, p, net, regle, scene):
    """Le calque joue ce son-là, fait du sien"""
    if not propre(o):
        o[BRUT] = bpy.data.sounds.load(bpy.path.abspath(o["ak_son"]), check_existing=True)
    for k, r in ((NET, net), (REGLE, regle)):
        if r:
            o[k] = [int(v) for v in r]
        elif k in o:
            del o[k]
    _change(o, p, scene)


def rend(o, scene):
    """Le calque retrouve son son d'origine"""
    if propre(o):
        p = vrai(o)
        for k in (BRUT, NET, REGLE):
            if k in o:
                del o[k]
        _change(o, p, scene)


def pose(context, p, image):
    """Un calque de son pour cette prise, qui commence à cette image"""
    context.scene.frame_set(image)
    return sound.new(context, p)
