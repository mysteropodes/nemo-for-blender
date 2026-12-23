"""Flou de mouvement par calque. PARTIE sonde|calques|parents"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
C = bpy.context; part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part != nom: return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
def carre(nom, y):
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); o = C.object; o.name = nom; o.scale = (.12, .12, 1); o.location = (-1.5, y, 0); o.keyframe_insert("location", frame=0); o.location.x = 1.5; o.keyframe_insert("location", frame=10); return o
def bord(p, y, W):
    L = [p(x, y)[0] for x in range(W)]; lo, hi = min(L), max(L); return sum(lo + (hi - lo) * .06 < v < hi - (hi - lo) * .06 for v in L)
def net(p, y): return bord(p, y, 480) <= 5
def centre(p, y): L = [x for x in range(480) if p(x, y)[0] > 40]; return (L[0] + L[-1]) / 2
@essai("calques")
def _():
    compo(480, 270); a = carre("A", .8); b = carre("B", 0); a.ak_flou = True; ok("le premier calque allumé allume la compo", sc.render.use_motion_blur); C.view_layer.update(); ok("seize échantillons", sc.eevee.motion_blur_steps == 16, sc.eevee.motion_blur_steps)
    p = rendu("un", 5); ok("A est flou", bord(p, 215, 480) > 25, bord(p, 215, 480)); ok("B reste net", net(p, 135), bord(p, 135, 480)); ok("tous deux centrés au même endroit", abs(centre(p, 215) - centre(p, 135)) < 1.6, (centre(p, 215), centre(p, 135)))
    ok("les modificateurs se rendorment", all(m.mute for m in __import__("bl_ext.user_default.nemo_kit.fx_time", fromlist=["x"]).T().curves_for(b, "location")[0].modifiers))
    fc = [c for c in b.animation_data.action.layers[0].strips[0].channelbags[0].fcurves][0]; ok("la courbe garde ses demi-images en édition", abs(fc.evaluate(5.5) - fc.evaluate(5)) > .05)
    sc.render.motion_blur_shutter = 1.0; p = rendu("plein", 7); ok("360° : flou plus long, B toujours net", bord(p, 215, 480) > 45 and net(p, 135), (bord(p, 215, 480), bord(p, 135, 480))); sc.render.motion_blur_shutter = .5
    p = rendu("zero", 0); ok("à l'image 0, B est net", net(p, 135), bord(p, 135, 480))
    sc.render.use_motion_blur = False; C.view_layer.update(); ok("compo éteinte : plus rien sur les courbes", not fc.modifiers); p = rendu("sans", 5); ok("et tout est net", net(p, 215))
@essai("parents")
def _():
    compo(480, 270); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="NULL"); n = C.object
    for f, x in ((0, -1.5), (10, 1.5)): n.location = (x, 0, 0); n.keyframe_insert("location", frame=f)
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); a = C.object; a.scale = (.12, .12, 1); a.parent = n; a.location.y = .8
    from bl_ext.user_default.nemo_kit import exprs, fx
    b = carre("B", 0); b.animation_data_clear(); pass
    a.ak_flou = True; C.view_layer.update(); p = rendu("par", 5); ok("flou hérité du parent", bord(p, 215, 480) > 25, bord(p, 215, 480))
    a.ak_flou = False; b.ak_flou = True; C.view_layer.update(); p = rendu("par2", 5); ok("calque et parent sans flou", net(p, 215), bord(p, 215, 480))
    b.ak_flou = False; q = carre("D", -.8); fx.add(C, q, "poster"); fx.set_param(q, fx.stack(q)[0][0], fx.FX["poster"][3][0], 12.5); C.view_layer.update(); bord1 = [bord(rendu(f"pal{f}", f), 55, 480) for f in (4, 5)]; ok("saccadé et net : pas de double image", max(bord1) <= 5, bord1)
print("FIN")
