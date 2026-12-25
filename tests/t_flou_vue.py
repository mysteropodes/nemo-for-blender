"""Le flou d'un calque de réglage posé tout en haut : la vue, à deux zooms et à demi-définition, montre le flou du rendu"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fx
from types import SimpleNamespace as NS
def monte():
    a = ajoute("ADJUST"); sel(a); C["r"] = a
    with vue(): bpy.ops.nemo_kit.fx_add(kind="blur")
    a[fx.prop(fx.stack(a)[-1][0], "rayon")] = 20.0; a.update_tag(); W().view_layer.update()
def pct(n):
    def f():
        with vue(): viewer.set_percent(bpy.context, n)
    return f
def demi(n): return lambda: setattr(S().render, "resolution_percentage", n)
def pareil(n):
    """À l'intérieur du cadre : au bord, la vue de Blender mélange le flou avec le vide autour"""
    def f():
        fusion_vue.refresh(S()); lisse(); v, x = posee()[0], rendu(n)[0]; d = np.abs(v - x).max(2)[45:-45, 45:-45] * 255
        if d.mean() >= 1.5: mini(n, v, x, d); print("DIAG zoom", viewer.percent(NS(region=G("VIEW_3D", "WINDOW"), space_data=A("VIEW_3D").spaces.active, scene=S())), "carte", gpu.platform.renderer_get(), flush=True)
        ok("vue = rendu, " + n, d.mean() < 1.5 and np.quantile(d, .99) < 10, (round(float(d.mean()), 2), "pire pour cent", round(float(np.quantile(d, .99)), 1)))
    return f
P2 = [rien, rien, rien]
lance([debut, cadre, monte, *P2, pareil("flou100"), shot("v100"), pct(50), *P2, pareil("flou50"), shot("v50"), pct(200), *P2, shot("v200"), pct(100), *P2, pareil("retour100")])
