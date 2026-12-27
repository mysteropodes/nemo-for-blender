"""Travailler à plusieurs : annuler sans danger.
Blender croit que rien n'a bougé depuis la dernière étape notée dans son historique : annuler par-dessus des calques arrivés entre-temps peut le faire planter. Juste avant, on note donc une étape à nous, puis on annule une fois de plus.
Les étapes se comptent par groupes : chaque étape à nous en ouvre un, et tout ce qu'on fait ensuite en est. Quitter un groupe, c'est n'avoir annulé que notre étape."""
import bpy
from . import partage_colis as colis

PAS = "ak_pas"                                          # le groupe, écrit dans les compos : il revient avec elles
_suivant = [0]                                          # jamais deux fois le même, tant que Blender est ouvert


def _lu():
    return max((k.get(PAS, 0) for k in colis.compos().values()), default=0)


def _ecrit(n):
    for k in colis.compos().values():
        if k.get(PAS, 0) != n:
            k[PAS] = n


def pousse(s):
    """Note une étape à nous"""
    _suivant[0] += 1
    s.groupe, s.a_noter, s.defait = _suivant[0], False, False
    _ecrit(s.groupe)
    bpy.ops.ed.undo_push(message="Partage")


def change(s):
    """Quelque chose est arrivé d'un autre, ou vient d'être remis. Après une annulation, il n'y a plus rien à rétablir : le projet n'est plus celui d'avant"""
    s.a_noter = True
    _ecrit(s.groupe)
    if s.defait:
        pousse(s)


def avant(s):
    """Juste avant d'annuler"""
    if s.a_noter:
        pousse(s)


def apres(s, annule):
    """Juste après avoir annulé, ou rétabli"""
    n = _lu()
    if annule and n != s.groupe:
        s.dus += 1
    s.groupe, s.defait = n, True


def finit(s):
    """Annule aussi ce que la personne voulait annuler, au-delà de nos étapes"""
    while s.dus > 0:
        s.dus -= 1
        if not bpy.ops.ed.undo.poll() or "FINISHED" not in bpy.ops.ed.undo():
            s.dus = 0


def oublie():
    for k in colis.compos().values():
        if PAS in k:
            del k[PAS]
