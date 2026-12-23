"""Le GIF en fenêtre : rendu sans bloquer, assemblage, réglages remis"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import web
F = os.path.join(OUT, "fenetre.gif")
def debut():
    if os.path.exists(F): os.remove(F)
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, .3, .1)); o = bpy.context.object; o.scale = (.4, .4, 1)
        for f, x in ((0, -5), (20, 5)): o.location.x = x; o.keyframe_insert("location", frame=f)
        S().frame_end = 20; S().ak_web.width, S().ak_web.skip = 320, 2; R["avant"] = (S().render.filepath, S().frame_step, S().render.resolution_percentage, S().frame_end)
        bpy.ops.nemo_kit.web("EXEC_DEFAULT", kind="GIF", filepath=F)
def fini():
    ok("GIF écrit en fenêtre", os.path.exists(F) and os.path.getsize(F) > 2000 and not web._gif, S().get("ak_web_dit")); ok("réglages remis", R["avant"] == (S().render.filepath, S().frame_step, S().render.resolution_percentage, S().frame_end), R["avant"])
deroule([esc, debut] + [rien] * 60 + [fini], .3)
