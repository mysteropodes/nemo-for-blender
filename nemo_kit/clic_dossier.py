"""Cliquer les cases d'un dossier : œil, solo, cadenas, étiquette, triangle, et son cube 3D"""
import bpy
from . import cases_groupe, folders, folders_ops, fx_groupes_ui, fx_pile, precomp, skin, tl_data, tl_places


def left(context, event, c, mx, u, w):
    """None : le clic est ailleurs. Sinon c'est fait, et le menu à ouvrir s'il y en a un"""
    near = lambda x: abs(mx - u(x)) <= u(8)
    if mx < u(tl_places.EYE + 8):
        cases_groupe.bascule(context, c, "ak_visible")
    elif near(tl_places.SOLO):
        cases_groupe.bascule(context, c, "ak_solo", event.alt)
    elif near(tl_places.LOCK):
        cases_groupe.bascule(context, c, "hide_select")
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


def titre(event, o, row):
    """Plie ou déplie un groupe : Transformation, Effets, ou les réglages d'un effet long. Avec Cmd (Ctrl), tout ce qu'il contient"""
    all_ = event.oskey or event.ctrl
    if row.startswith(skin.GP_ROW):
        i, g = row[len(skin.GP_ROW):].split(":")
        return fx_groupes_ui.fold(o, i, g, all_)
    k = row[len(skin.GR_ROW):]
    tl_data.plie(o, [k] + ([f"FX{q[0]}" for q in fx_pile.stack(o)] if k == "FX" and all_ else []), k not in tl_data.plis(o))
