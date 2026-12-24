"""Revenir dans une compo par le sélecteur de scène de Blender : ses compos posées s'accordent aussitôt, comme par la navigation du kit.
Sans cela, Blender ne signale rien, et la compo montre l'ancien contenu jusqu'au prochain geste."""
import bpy
from . import comp_layer
from .comp_lien import HERE
from .units import backstage

_nous = object()


def _change():
    w = bpy.context.window
    s = w.scene if w else None
    if s and HERE in s and not backstage(s):
        comp_layer.ask()


@bpy.app.handlers.persistent
def _ecoute(*_a):
    """Ouvrir un projet coupe l'écoute : elle est reprise à chaque fois"""
    bpy.msgbus.clear_by_owner(_nous)
    bpy.msgbus.subscribe_rna(key=(bpy.types.Window, "scene"), owner=_nous, args=(), notify=_change)


def register():
    bpy.app.handlers.load_post.append(_ecoute)
    _ecoute()


def unregister():
    if _ecoute in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_ecoute)
    bpy.msgbus.clear_by_owner(_nous)
