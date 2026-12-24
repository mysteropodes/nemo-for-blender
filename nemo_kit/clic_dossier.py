"""Cliquer les cases d'un dossier : œil, solo, cadenas, étiquette, triangle, et son cube 3D"""
import bpy
from . import folders, folders_ops, precomp, tl_places


def left(context, event, c, mx, u, w):
    """None : le clic est ailleurs. Sinon c'est fait, et le menu à ouvrir s'il y en a un"""
    near = lambda x: abs(mx - u(x)) <= u(8)
    if mx < u(tl_places.EYE + 8):
        c.ak_hide = not c.ak_hide
    elif near(tl_places.SOLO):
        c.ak_solo = not c.ak_solo
    elif near(tl_places.LOCK):
        c.ak_lock = not c.ak_lock
    elif near(tl_places.LABEL):
        folders.focus(context, c)
        context.view_layer.objects.active = precomp.ctl(c)
        return "AK_MT_label"
    elif near(tl_places.TWIRL):
        if event.ctrl or event.oskey:                   # Cmd (Ctrl) : ses propriétés
            folders_ops.geometry(context.scene, c)
        else:
            c.ak_ouvert = not c.ak_ouvert
    elif "fx" in w and abs(mx - w["cube"]) <= u(10) and precomp.ctl(c) and not c.ak_lock:
        folders.focus(context, c)
        bpy.ops.nemo_kit.layer_3d()
    else:
        return None
    return ""
