"""Le liseré de sélection de Blender entoure chaque grain et cache ses couleurs : on l'éteint tant qu'un calque à particules est sélectionné. Le cadre du kit suffit."""
import bpy

from .reperes import in_comp
from .fx_grains_table import KIND
from .fx_pile import stack

MARK = "ak_sans_lisere"                                 # sur l'écran : c'est nous qui l'avons éteint, donc à nous de le rallumer


def sown(o):
    return "ak_fx" in o and any(k == KIND and on for _i, k, on in stack(o))


def settle(screen, off):
    if off == bool(screen.get(MARK)):
        return
    views = [a.spaces.active.overlay for a in screen.areas if a.type == "VIEW_3D"]
    if off:
        views = [v for v in views if v.show_outline_selected]
        if not views:                                   # déjà éteint par l'utilisateur : rien à rallumer plus tard
            return
        screen[MARK] = 1
    else:
        del screen[MARK]
    for v in views:
        v.show_outline_selected = not off


@bpy.app.handlers.persistent
def _watch(*_a):
    """bpy.context.window est vide hors d'un clic : on passe toutes les fenêtres"""
    for w in getattr(bpy.context.window_manager, "windows", ()):
        if w.screen is None:                            # une fenêtre qui s'ouvre ou se ferme n'a pas encore, ou plus, d'écran
            continue
        settle(w.screen, in_comp(w.scene) and any(sown(o) for o in w.view_layer.objects.selected))


def register():
    bpy.app.handlers.depsgraph_update_post.append(_watch)


def unregister():
    if _watch in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_watch)
