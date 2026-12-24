# Calques d'effets : vitesse de la lecture à 1920 × 1080, tout en haut (chemin d'avant) puis sous un calque
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_vue
from bl_ext.user_default.nemo_kit import fusion_ordre
from bl_ext.user_default.nemo_kit import fx, layers
C["t"] = []
def grand():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=1920, height=1080, fps=60, seconds=4, color=(.05, .06, .08), mode="2D")
    ajoute("SOLID", color=(.35, .12, .5)); ajoute("TEXT")
    for i in range(8):
        o = ajoute("RECT", color=(.9, .1 * i, .1)); o.scale = (.5, .5, 1); o.location.x = i - 4; o.keyframe_insert("location", frame=0); o.location.x = 4 - i; o.keyframe_insert("location", frame=200)
    S().render.fps = 60
def met(n, sous):
    for o in [o for o in S().objects if "ak_adjust" in o or o.name == "Haut"]: bpy.data.objects.remove(o)
    for k in range(n):
        a = ajoute("ADJUST"); sel(a)
        with vue(): bpy.ops.nemo_kit.fx_add(kind=("curves", "blur", "vignette")[k])
        if sous and k < n - 1: t = ajoute("RECT", color=(.1, .3, .9)); t.name = "Entre"; t.scale = (.2, .2, 1)
    if sous: t = ajoute("TEXT"); t.name = "Haut"
    S().frame_set(1); W().view_layer.update(); lisse(); C["t"], C["n"] = [], (n, "sous un calque" if sous else "tout en haut"); ok(f"{C['n']}", len(fusion_ordre.cuts(S())) == (n if sous else 0)); joue()
def mesure(*a, vieux=fusion_vue._compose):
    t = time.perf_counter(); yield from vieux(*a); carte_finie(); C["t"].append(time.perf_counter() - t)
fusion_vue._compose = mesure
def fin():
    d = time.time() - nb[1]; print("INFO", *C["n"], ":", round(nb[0] / d, 1), "images par seconde ; image composée", round(sorted(C["t"])[len(C["t"]) // 2] * 1000 if C["t"] else 0, 1), "ms")
    with vue(): bpy.ops.screen.animation_cancel(restore_frame=False)
    bpy.app.handlers.frame_change_post.remove(compte)
suite = [grand, cadre, rien, rien]
for n, s in ((0, False), (1, False), (3, False), (1, True), (3, True)): suite += [lambda n=n, s=s: met(n, s), *[rien] * 8, fin, rien]
lance(suite, .4)
