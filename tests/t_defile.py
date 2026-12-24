"""En défilant dans les calques, rien ne doit passer sur la règle du temps, la recherche ni les titres de colonnes."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
REF = {}
def calques():
    for i, o in enumerate([q for q in S().objects if q.get("ak_calque")]):
        T.unfold(o); o.location = (i, 0, 0); o.keyframe_insert("location", frame=5); o.location = (i, 1, 0); o.keyframe_insert("location", frame=30 + i)
        o.select_set(i % 3 == 0)
def bande(nom, scroll, controle=True):
    """capture, et compare l'en-tête à celui de la timeline non défilée"""
    p = f"{OUT}/{nom}_{scroll}.png"
    def pose(): S().ak_defile = scroll; T.redraw()
    def lit():
        bpy.ops.screen.screenshot(filepath=p); im = bpy.data.images.load(p, check_existing=False); w, h = im.size
        a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)[..., :3]; bpy.data.images.remove(im); k = w / W().width; out = {}
        for r in ("WINDOW", "CHANNELS"):
            g = G("DOPESHEET_EDITOR", r); y0 = T.marker_band(g)[0] + 2; out[r] = a[int((g.y + y0) * k):int((g.y + g.height) * k), int(g.x * k) + 2:int((g.x + g.width) * k) - 2]
        if nom not in REF: REF[nom] = out; return
        for r, q in out.items(): d = np.abs(q - REF[nom][r]).max(2) > .04; ok(f"{nom}, défilé de {scroll} : en-tête intact ({r})", d.sum() < 6, (int(d.sum()), "pixels", [np.argwhere(d.any(k)).ravel()[[0, -1]].tolist() for k in (1, 0)] if d.any() else "", q[d][:3].round(2).tolist(), REF[nom][r][d][:3].round(2).tolist()))
    return [pose, rien, rien, lit]
def menu():
    """clic droit dans l'en-tête, au-dessus d'une ligne cachée"""
    g = G("DOPESHEET_EDITOR", "WINDOW"); T.pick(bpy.context, []); R["n"] = sum(o.select_get() for o in S().objects); y = g.y + T.marker_band(g)[0] + 6; clic(g.x + 300, y, "RIGHTMOUSE")
Q = [esc, *[q for i in range(9) for q in (op("add_layer", kind="RECT" if i % 2 else "ELLIPSE"), rien)], calques, rien,
     *[q for d in (0, 7, 18, 30, 44, 61, 90) for q in bande("compo", d)], menu, rien, lambda: ok("clic droit sur l'en-tête : aucune ligne cachée choisie", not any(o.select_get() for o in S().objects)), lambda: touche("ESC", "DOPESHEET_EDITOR"), rien,
     op("mode2d", on=True), *[rien] * 12, *[q for d in (0, 18, 44) for q in bande("anim2d", d)]]
deroule(Q, .12)
