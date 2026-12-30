"""Les images des vitrines : pour les effets une planche d'images fixes, et pour chaque effet ou préréglage une petite planche de douze images qui bougent.
Lues pendant un temps mort, la planche entière une fois, les animées seulement quand on les regarde."""
import json
import os
import time
import bpy
from . import projet_vignettes as pics

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
COLS, ROWS, N, FPS, KEEP = 4, 3, 12, 12, 96             # une planche animée : quatre images sur trois rangs ; au-delà de 96 en mémoire, on oublie les plus anciennes
still = {"asked": False, "tex": None, "at": {}, "grid": (1, 1), "moves": set(), "loops": set()}
_ready, _tex, _todo = {}, {}, []                        # lu, pas encore donné à la carte graphique ; planches animées ; à lire
told = [lambda: None]                                   # quoi redessiner quand une image arrive


def _read(name):
    """Une image du kit en nombres : (données, largeur, hauteur)"""
    import numpy as np
    i = bpy.data.images.load(name if os.path.isabs(name) else os.path.join(HERE, *name.split("/")))
    try:
        w, h = i.size
        if not 0 < w <= 4096 or not 0 < h <= 4096:
            raise ValueError(name)
        A = np.empty(w * h * 4, np.float32)
        i.pixels.foreach_get(A)
        return A, w, h
    finally:
        bpy.data.images.remove(i)


def _load():
    if pics._busy():
        return .4
    try:
        if not still["at"]:
            with open(os.path.join(HERE, "effets.json"), encoding="utf-8") as f:
                d = json.load(f)
            _ready[""] = _read("effets.jpg")
            still.update(at={k: n for n, k in enumerate(d["effets"])}, grid=(d["colonnes"], d["rangees"]), moves=set(d.get("anime", ())), loops=set(d.get("boucle", ())))
        elif _todo:
            k = _todo.pop()
            _tex[k] = None                              # illisible, elle le reste : on ne la redemande pas à chaque dessin
            _ready[k] = _read(k if "." in k else f"effets/{k}.webp")
    except (OSError, RuntimeError, ValueError, KeyError):
        pass                                            # sans images, les noms suffisent
    told[0]()
    return .01 if _todo else None


def _later():
    if not bpy.app.timers.is_registered(_load):
        bpy.app.timers.register(_load, first_interval=.02, persistent=True)


def _give(k):
    import gpu
    A, w, h = _ready.pop(k)
    return gpu.types.GPUTexture((w, h), format="RGBA8", data=gpu.types.Buffer("FLOAT", w * h * 4, A))


def sheet():
    """La planche des images fixes, None si elle n'est pas encore lue"""
    if "" in _ready:
        still["tex"] = _give("")
    elif not still["asked"]:
        still["asked"] = True
        _later()
    return still["tex"]


def moving(k):
    """La planche animée d'un effet, ou celle d'un fichier ; None s'il n'en a pas ou pas encore"""
    if k not in still["moves"] and "." not in k:
        return None
    if k in _ready:
        _tex.pop(k, None)
        if len(_tex) >= KEEP:
            _tex.pop(next(iter(_tex)))
        _tex[k] = _give(k)
    elif k in _tex:
        _tex[k] = _tex.pop(k)                           # regardée à l'instant : la dernière à partir
    else:
        if k not in _todo:
            _todo.append(k)
        _later()
    return _tex.get(k)


def frame(k, once=False):
    """L'image du moment : en boucle, ou aller et retour avec une pause aux deux bouts. once : du début à la fin, une pause, et on recommence"""
    t = int(time.monotonic() * FPS)
    if once:
        return min(t % (N + 7), N - 1)
    if k in still["loops"]:
        return t % N
    t %= 2 * N + 8
    return min(t, N - 1) if t < N + 6 else max(0, 2 * N + 5 - t)


def place(k, n=None):
    """Où lire l'effet : (gauche, bas, largeur, hauteur) de 0 à 1 dans sa planche"""
    (c, r), n = (still["grid"], still["at"][k]) if n is None else ((COLS, ROWS), n)
    return n % c / c, 1 - (n // c + 1) / r, 1 / c, 1 / r


def draw(tex, boxes, r, force, lineaire=False):
    """Des vignettes d'une même planche, d'un seul envoi : [((gauche, bas, largeur, hauteur) dans la planche, x0, y0, x1, y1)]"""
    import gpu
    from gpu_extras.batch import batch_for_shader
    pos, uv, loc, tris = [], [], [], []
    e, f = .5 / tex.width, .5 / tex.height              # un demi-point en dedans : rien ne déborde de la voisine
    for (a, b, w, h), x0, y0, x1, y1 in boxes:
        hx, hy, v = (x1 - x0) / 2, (y1 - y0) / 2, len(pos)
        pos += [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        uv += [(a + e, b + f), (a + w - e, b + f), (a + w - e, b + h - f), (a + e, b + h - f)]
        loc += [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        tris += [(v, v + 1, v + 2), (v, v + 2, v + 3)]
    if not pos:
        return
    sh = pics._get()
    gpu.state.blend_set("ALPHA")
    sh.bind()
    sh.uniform_sampler("image", tex)
    sh.uniform_float("demi", loc[2])
    sh.uniform_float("rayon", r)
    sh.uniform_float("force", force)
    sh.uniform_float("lineaire", float(lineaire))
    batch_for_shader(sh, "TRIS", {"pos": pos, "uv": uv, "loc": loc}, indices=tris).draw(sh)


def lost(k):
    """Cette planche a changé : la relire"""
    _tex.pop(k, None)
    _ready.pop(k, None)


def forget():
    if bpy.app.timers.is_registered(_load):
        bpy.app.timers.unregister(_load)
    still.update(asked=False, tex=None, at={})
    for d in (_ready, _tex, _todo):
        d.clear()
