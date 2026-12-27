"""Travailler à plusieurs : annuler sans danger.
Blender croit que rien n'a bougé depuis la dernière étape notée dans son historique : annuler par-dessus des calques arrivés entre-temps peut le faire planter. Juste avant, on note donc deux étapes à nous, dont la première est marquée.
Une annulation simple tombe alors sur la marque : rien n'est encore défait, il en faut deux de plus. Un saut dans l'historique, ou une opération réglée après coup, tombe ailleurs, là où la personne le voulait."""
import bpy
from . import partage_colis as colis

PAS = "ak_pas"                                          # la marque, écrite dans les compos : elle revient avec elles
MODES = {"OBJECT", "PAINT_GREASE_PENCIL"}              # ailleurs, Blender n'annule que ce qu'on édite, et rien n'arrive


def _marque(oui):
    for k in colis.compos().values():
        if oui:
            k[PAS] = 1
        elif PAS in k:
            del k[PAS]


def pousse(s):
    """Note deux étapes à nous"""
    s.a_noter = s.defait = False
    _marque(True)
    bpy.ops.ed.undo_push(message="Partage (repère)")
    _marque(False)
    bpy.ops.ed.undo_push(message="Partage")


def change(s):
    """Quelque chose est arrivé d'un autre, ou vient d'être remis. Après une annulation, il n'y a plus rien à rétablir : le projet n'est plus celui d'avant"""
    s.a_noter = True
    if s.defait and bpy.context.mode in MODES:
        pousse(s)


def avant(s):
    """Juste avant d'annuler"""
    if s.a_noter and bpy.context.mode in MODES:
        pousse(s)


def apres(s, annule):
    """Juste après avoir annulé, ou rétabli"""
    ici = any(PAS in k for k in colis.compos().values())
    if not annule:
        s.dus = 0
    elif ici:
        s.dus += 2
    if ici:
        _marque(False)
    s.defait = True


def finit(s):
    """Annule aussi ce que la personne voulait annuler, au-delà de nos étapes"""
    if s.dus and not bpy.ops.ed.redo.poll():            # l'horloge a tardé, et un geste neuf est venu depuis : ce n'est pas lui qu'on voulait annuler
        s.dus = 0
    while s.dus > 0:
        s.dus -= 1
        if not bpy.ops.ed.undo.poll() or "FINISHED" not in bpy.ops.ed.undo():
            s.dus = 0
