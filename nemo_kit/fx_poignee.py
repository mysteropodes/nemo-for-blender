"""La poignée au bout du titre de chaque effet, dans Options d'effet : la montrer, et retrouver dans l'image du volet où Blender l'a posée"""
import bpy
import bpy.utils.previews
from . import fx_ordre

tenus = []                                              # les effets qu'on est en train de tirer
_pics = None


def montre(r, i):
    if _pics is None or not 0 < i <= fx_ordre.MARQUES:
        return
    k = str(i)
    if k not in _pics:
        p = _pics.new(k)
        p.image_size = 32, 32
        p.image_pixels_float = fx_ordre.dessin(i)
    r.label(text="", icon_value=_pics[k].icon_id)


def lire(r, q, u):
    """À appeler pendant le dessin du volet. q : sa place, donnée par peek → {numéro : (x, y)} des poignées visibles"""
    import gpu
    import numpy as np
    x = max(0, int(q[3] - 60 * u))                      # elles sont toutes au bord droit
    w = min(int(60 * u), r.width - x)
    if w < 8:
        return {}
    b = gpu.state.active_framebuffer_get().read_color(x, 0, w, r.height, 4, 0, "UBYTE")
    b.dimensions = w * r.height * 4
    return {i: (x + a, y) for i, (a, y) in fx_ordre.poignees(np.array(b, dtype=np.uint8).reshape(r.height, w, 4), u).items()}


def register():
    global _pics
    if not bpy.app.background:
        _pics = bpy.utils.previews.new()


def unregister():
    global _pics
    if _pics is not None:
        bpy.utils.previews.remove(_pics)
        _pics = None
