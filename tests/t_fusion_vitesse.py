# Modes de fusion : vitesse de la lecture à 1920 × 1080, avec 0, 1, 3 et 8 calques fondus qui bougent
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_vue
L = []
def grand():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=1920, height=1080, fps=60, seconds=4, color=(.05, .06, .08), mode="2D")
    ajoute("SOLID", color=(.35, .12, .5)); ajoute("TEXT")
    for i in range(8):
        o = ajoute("RECT", color=(.9, .1 * i, .1)); o.scale = (.5, .5, 1); o["ak_opacite"] = 50.0; o.location.x = i - 4; o.keyframe_insert("location", frame=0); o.location.x = 4 - i; o.keyframe_insert("location", frame=200); L.append(o)
    ajoute("TEXT"); S().render.fps = 60
def met(n):
    for i, o in enumerate(L): o.active_material.ak_mode = ("MULTIPLY", "OVERLAY", "HUE")[i % 3] if i < n else "NORMAL"
    S().frame_set(1); W().view_layer.update(); lisse(); C["t"], C["n"] = [], n; joue()
def mesure(*a, vieux=fusion_vue._compose):
    """Temps d'une image fondue, carte graphique comprise"""
    t = time.perf_counter(); yield from vieux(*a); carte_finie(); C["t"].append(time.perf_counter() - t)
fusion_vue._compose = mesure; C["t"] = []
def fin():
    d = time.time() - nb[1]; print("INFO", C["n"], "calques fondus :", round(nb[0] / d, 1), "images par seconde ; image fondue", round(sorted(C["t"])[len(C["t"]) // 2] * 1000 if C["t"] else 0, 1), "ms"); C[C["n"]] = nb[0] / d
    with vue(): bpy.ops.screen.animation_cancel(restore_frame=False)
    bpy.app.handlers.frame_change_post.remove(compte)
suite = [grand, cadre, rien, rien]
for n in (0, 1, 3, 8): suite += [lambda n=n: met(n), *[rien] * 8, fin, rien]
lance(suite + [lambda: vite("3 calques fondus : au moins 24 images par seconde", C[3] >= 24, C[3])], .4)
