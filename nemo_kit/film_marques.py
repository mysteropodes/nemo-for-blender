"""Les marques d'une compo posée « par sa caméra » (filmed.py), et ce qu'elles disent à ceux qui parcourent les calques."""
import bpy
from . import dossier
from .comp_lu import comp_of

FILM, SHEET = "ak_filme", "ak_feuille"                 # sur le contrôle d'une compo posée : filmée par sa propre caméra ; la feuille où se pose son image
PRISE = "Nemo Kit – prise"                              # début du nom de la scène qui filme, et de l'image qu'elle remplit
BARE = "ak_nu"                                          # sur une scène de passage : la feuille d'une compo filmée se dessine pleine

_S = []                                                 # l'atelier qui les filme : il s'inscrit ici de lui-même, voir filmed.py


def studio():
    """Ce qui filme les compos posées (filmed.py), pour ceux dont il se sert lui-même"""
    return _S[0]


def filmed_(k):
    """Posée « par sa caméra » ?"""
    return k is not None and FILM in k


def shots(scene):
    """{objet: contrôle de la compo filmée qui le contient, la plus proche}"""
    out = {}

    def walk(c, k):
        for o in c.objects if k is not None else ():
            out[o] = k
        for q in c.children:
            x = q.get("ak_ctl")
            walk(q, x if isinstance(x, bpy.types.Object) and FILM in x else k)
    walk(scene.collection, None)
    return out


def on(k):
    return k is not None and FILM in k and comp_of(k) is not None


def films(scene):
    """Contrôles des compos filmées de cette scène, les plus profondes d'abord"""
    out = []

    def walk(c):
        for q in c.children:
            walk(q)
            k = dossier.ctl(q)
            if on(k):
                out.append(k)
    walk(scene.collection)
    return out


def mondes(scene):
    """Les décors des compos filmées : rien d'autre, dans cette compo, ne dit qu'ils s'y voient"""
    return {s.world for s in (comp_of(k) for k in films(scene)) if s.world is not None}
