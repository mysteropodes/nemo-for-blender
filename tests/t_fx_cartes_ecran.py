"""Options d'effet à l'écran : les cartes, repliées, éteintes, animées ; et une carte de particules. Les captures se regardent"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from bl_ext.user_default.nemo_kit import fx, fx_cartes as K, fx_pile, fx_unites as U, panes, peek
o = lambda: O("Rectangle"); P = lambda i, *k: "\n".join(f'["fx{i}_{q}"]' for q in k)
def cree():
    with vue():
        for k in ("RECT",): bpy.ops.nemo_kit.add_layer(kind=k)
        for k in ("glow", "tint", "twirl", "shadow", "stroke"): bpy.ops.nemo_kit.fx_add(kind=k)
    S().frame_set(5); o().ak_plis = "V5\n"; panes.show(bpy.context, "Effets", "L")
def anime():
    with vue():
        bpy.ops.nemo_kit.fx_cle(do="WATCH", paths=P(1, "rayon")); S().frame_set(20); o().ak_x1_0 = 120; bpy.ops.nemo_kit.fx_cle(do="WATCH", paths=P(3, "x", "y")); S().frame_set(12); bpy.ops.nemo_kit.fx_edit(do="TOGGLE", i=4)
def pan(): return next(r for a in W().screen.areas if panes.side_of(a) == "L" for r in a.regions if r.type == "UI")
def grains():
    with vue():
        [bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=q[0]) for q in fx_pile.stack(o())]; bpy.ops.nemo_kit.fx_add(kind="degrade"); bpy.ops.nemo_kit.fx_add(kind="grains")
def fait(do, *k, i=1):
    """Un bouton de la carte, appuyé dans son volet"""
    def f():
        a = next(a for a in W().screen.areas if panes.side_of(a) == "L")
        with bpy.context.temp_override(window=W(), area=a, region=pan(), object=o()):
            bpy.ops.nemo_kit.fx_fold("INVOKE_DEFAULT", i=i) if do == "FOLD" else bpy.ops.nemo_kit.fx_cle(do=do, paths=P(i, *k))
    return f
cles = lambda i, k: [round(q.co.x) for c in T.curves_for(o(), f'["fx{i}_{k}"]') for q in c.keyframe_points]
image = lambda: S().frame_current
def unites():
    """Le champ montre une unité, la valeur rangée ne change pas"""
    import math
    r = o().bl_rna.properties; a, x, q = U.field("twirl", 3, 0), U.field("glow", 1, 0), U.field("shadow", 4, 1)
    ok("un angle, des pixels, des pour cent", [r[k].subtype for k in (a, x, q)] == ["ANGLE", "PIXEL", "PERCENTAGE"], [(k, r[k].subtype) for k in (a, x, q)])
    d = o()['fx3_angle']; setattr(o(), a, math.radians(45)); ok("45° à l'écran, 45 dans le fichier", abs(o()["fx3_angle"] - 45) < .01, (d, o()["fx3_angle"])); setattr(o(), a, math.radians(d))
def rien_choisi(): bpy.ops.object.select_all(action="DESELECT")
deroule([esc, cree, *[rien] * 8, shot("cartes"), anime, *[rien] * 5, shot("animees"), lambda: ok("X et Y ont chacun leur clé", all(T.curves_for(o(), f'["fx3_{k}"]') for k in "xy")), unites, fait("FOLD"), lambda: ok("repliée, sans toucher à la timeline", K.shut(o(), 1) and "FX1" not in o().ak_plis, o().ak_plis), rien, rien, shot("repliee"), fait("FOLD"), lambda: ok("rouverte", not K.shut(o(), 1)),
    fait("PREV", "rayon"), lambda: ok("flèche : la clé d'avant", image() == cles(1, "rayon")[0], (image(), cles(1, "rayon"))), fait("NEXT", "rayon"), lambda: ok("flèche : la clé d'après", image() == cles(1, "rayon")[1], (image(), cles(1, "rayon"))),
    lambda: S().frame_set(30), fait("KEY", "x", "y", i=3), lambda: ok("le losange pose une clé sur X et sur Y", 30 in cles(3, "x") and 30 in cles(3, "y"), (cles(3, "x"), cles(3, "y"))), fait("KEY", "x", "y", i=3), lambda: ok("et la retire", 30 not in cles(3, "x") + cles(3, "y"), (cles(3, "x"), cles(3, "y"))),
    lambda: o().__setitem__("fx4_opacite", 12.0) if "fx4_opacite" in o() else None, fait("RESET", "opacite", i=4), lambda: ok("la valeur de départ revient", abs(o()["fx4_opacite"] - 50) < .01, o().get("fx4_opacite")), fait("WATCH", "rayon"), lambda: ok("le chronomètre éteint retire les clés", not cles(1, "rayon"), cles(1, "rayon")), grains, *[rien] * 5, shot("grains"), rien_choisi, rien, rien, shot("vide")])
