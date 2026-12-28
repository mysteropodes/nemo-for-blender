"""Alt et tirer un média du panneau Projet sur un calque : il remplace celui du calque, qui garde sa place, ses clés, ses effets et ses caches"""
import bpy
from . import footage, projet_lu, tire_calque
from .reperes import T

NON = "Alt : lâcher sur un calque qui a une image, une vidéo ou un son"


def media(o):
    from . import temps_video
    from .fx_noeuds import image_node
    return o is not None and bool(o.get("ak_son") or temps_video.source(o) or image_node(o))


def voulu(event, L):
    """Alt, et un seul fichier en main. Une suite d'images ne se remplace pas ainsi"""
    return event.alt and len(L) == 1 and L[0].kind in projet_lu.MEDIA and L[0].kind != "SEQUENCE" and bool(L[0].path)


def suit(context, event, x):
    """La souris avance → vrai si on peut le lâcher là"""
    _dedans, o = tire_calque.vise(context, event)
    bon = media(o)
    tire_calque.montre(o if bon else None)
    context.window.cursor_modal_set("CROSSHAIR" if bon else "STOP")
    context.workspace.status_text_set(f"Remplacer le média de « {o.name} » par « {x.name} »" if bon else NON)
    return bon


def lache(op, context, event, x):
    _dedans, o = tire_calque.vise(context, event)
    if not media(o):
        return False
    mal = footage.swap(o, bpy.path.abspath(x.path), context.scene)
    if mal:
        op.report({"WARNING"}, mal)
        return False
    T().pick(context, [o])
    context.view_layer.objects.active = o
    bpy.ops.ed.undo_push(message="Remplacer le média")
    return True
