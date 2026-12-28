"""La fenêtre qui montre le rendu suit la compo ouverte.
Restée sur l'autre compo, elle y replaçait les calques que les deux compos partagent : le cadre de sélection et ses poignées se dessinaient à côté."""
import bpy
from .units import in_comp


def suit():
    """Une fenêtre de rendu : provisoire, avec une image pour seul contenu. Pendant un rendu, rien ne bouge"""
    W = bpy.context.window_manager.windows
    if len(W) < 2 or bpy.app.is_job_running("RENDER"):
        return
    s = next((w.scene for w in W if not w.screen.is_temporary), None)
    for w in W if s and in_comp(s) else ():
        if w.screen.is_temporary and w.scene != s and all(a.type == "IMAGE_EDITOR" for a in w.screen.areas):
            w.scene = s


def _change():
    """Changer de compo redessine la vue : Blender n'en dit rien d'autre"""
    if len(bpy.context.window_manager.windows) > 1 and not bpy.app.timers.is_registered(suit):
        bpy.app.timers.register(suit, first_interval=0)


_trait = []


def register():
    if not bpy.app.background:
        _trait.append(bpy.types.SpaceView3D.draw_handler_add(_change, (), "WINDOW", "POST_PIXEL"))


def unregister():
    while _trait:
        bpy.types.SpaceView3D.draw_handler_remove(_trait.pop(), "WINDOW")
    if bpy.app.timers.is_registered(suit):
        bpy.app.timers.unregister(suit)
