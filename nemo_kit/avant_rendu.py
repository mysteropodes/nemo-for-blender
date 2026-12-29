"""Juste avant de lancer un rendu dans la fenêtre : tout ce que le kit accorde au départ d'un rendu l'est ici, dans le fil principal.
Blender n'annonce ce départ que dans le fil du rendu. Changer le projet de là, pendant que la fenêtre se dessine, peut le faire tomber : il ne doit plus rien y rester à faire."""
import bpy

ACCORDENT = ("comp_layer", "decor_veille", "exprs", "folder_time", "fx_echelle", "fx_rope_suivi", "index", "multiparent", "rig", "rive_calque")      # le reste ne prépare que le rendu lui-même


def accorde(s):
    """Les mêmes gestes, dans le même ordre que Blender les appelle. Refaits par lui un instant après, ils ne trouvent plus rien à changer"""
    ici = {f"{__package__}.{m}" for m in ACCORDENT}
    for f in list(bpy.app.handlers.render_init):
        if getattr(f, "__module__", "") in ici:
            f(s)
