"""Le point d'entrée et le point de sortie d'une vidéo ou d'une suite d'images, choisis dans la visionneuse (visionneuse.py).
Ils sont écrits sur les images du fichier : le projet les garde, et tout calque posé ensuite les respecte."""
import bpy
from . import footage, legeres, projet_lu as P, remap, sound
from .reperes import T

ENTREE, SORTIE = "ak_in", "ak_out"                      # la première et la dernière image à garder, comptées à partir de 1


def images(chemin):
    return [i for i in bpy.data.images if i.source in {"MOVIE", "SEQUENCE"} and i.filepath and P.full(legeres.chemin(i), i.library) == P.full(chemin)]


def etendue(img):
    """(numéro de la première image, combien il y en a)"""
    if img.source == "SEQUENCE":
        N = footage.numbers(P.full(img.filepath, img.library)) or [1]
        return N[0], N[-1] - N[0] + 1
    return 1, max(1, img.frame_duration) if img.source == "MOVIE" else 1


def bornes(chemin):
    """(première, dernière) image à garder, ou None si le média sert en entier"""
    return next(((int(i[ENTREE]), int(i[SORTIE])) for i in images(chemin) if ENTREE in i and SORTIE in i), None)


def note(chemin, B):
    """Écrit les points d'entrée et de sortie. None : le média sert en entier"""
    for i in images(chemin):
        if i.library:                                   # vient d'un autre fichier : rien ne s'y écrit
            continue
        for k, v in zip((ENTREE, SORTIE), B or (None, None)):
            if v is not None:
                i[k] = int(v)
            elif k in i:
                del i[k]


def coupe(context, o, B):
    """Le calque o, qu'on vient de poser à la tête de lecture, ne montre que ces images de sa vidéo, la première à la tête de lecture"""
    s = context.scene
    par, n = s.render.fps / s.render.fps_base / o["ak_fps"], int(o["ak_n"])
    a, b = (max(1, min(v, n)) for v in B)
    debut = round(o["ak_start"])
    remap.shift([o], -round((a - 1) * par))
    T().give_span(o, s)
    T().set_span(o, debut, debut + max(1, round((b - a + 1) * par)) - 1)
    sound.settle(s)
