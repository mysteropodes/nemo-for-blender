"""Les médias du projet : chaque fichier une seule fois, même s'il est lu par plusieurs calques, et ses points d'entrée et de sortie"""
import os
from collections import Counter
import bpy
from .fx_noeuds import image_node
from .reperes import T

ENTREE, SORTIE = "ak_in", "ak_out"                      # sur l'image : la première et la dernière image à garder, comptées à partir de 1
CACHES = ("ak_detourage",)                              # images fabriquées par le kit : pas des médias


class Media:
    def __init__(self, chemin, genre, donnee):
        self.chemin, self.genre, self.donnee, self.nom = chemin, genre, donnee, os.path.basename(chemin) or donnee.name


def cle(chemin):
    return os.path.normpath(bpy.path.abspath(chemin))


def tous():
    """Les médias, par nom"""
    M = {}
    for i in bpy.data.images:
        if i.source in {"FILE", "MOVIE", "SEQUENCE"} and i.filepath and not any(k in i for k in CACHES):
            M.setdefault(cle(i.filepath), Media(i.filepath, "IMAGE" if i.source == "FILE" else "VIDEO", i))
    for s in bpy.data.sounds:
        if s.filepath:
            M.setdefault(cle(s.filepath), Media(s.filepath, "SON", s))
    return sorted(M.values(), key=lambda m: m.nom.lower())


def emplois():
    """Combien de calques montrent chaque fichier"""
    n = Counter()
    for o in bpy.data.objects:
        if o.get("ak_calque"):
            t = image_node(o)
            if t and t.image and t.image.filepath:
                n[cle(t.image.filepath)] += 1
            elif o.get("ak_son"):
                n[cle(o["ak_son"])] += 1
    return n


def images(chemin):
    k = cle(chemin)
    return [i for i in bpy.data.images if i.source in {"MOVIE", "SEQUENCE"} and i.filepath and cle(i.filepath) == k]


def bornes(chemin):
    """(première, dernière) image à garder, ou None si le média sert en entier"""
    for i in images(chemin):
        if ENTREE in i and SORTIE in i:
            return int(i[ENTREE]), int(i[SORTIE])
    return None


def borne(chemin, a=None, b=None):
    """Note les points d'entrée et de sortie ; rien : le média sert en entier"""
    for i in images(chemin):
        for k, v in ((ENTREE, a), (SORTIE, b)):
            if a is not None and b is not None:
                i[k] = int(v)
            elif k in i:
                del i[k]


def coupe(context, o, B):
    """Le calque o, qu'on vient de poser à la tête de lecture, ne montre que ces images de sa vidéo, la première à la tête de lecture"""
    from . import remap, sound
    s = context.scene
    par, (a, b) = s.render.fps / s.render.fps_base / o["ak_fps"], B
    a, b = max(1, min(a, int(o["ak_n"]))), max(1, min(b, int(o["ak_n"])))
    debut = round(o["ak_start"])
    remap.shift([o], -round((a - 1) * par))
    T().give_span(o, s)
    T().set_span(o, debut, debut + max(1, round((b - a + 1) * par)) - 1)
    sound.settle(s)
