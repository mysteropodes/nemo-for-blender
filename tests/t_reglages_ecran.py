"""À l'écran : Réglages de composition (cadence, drop frame, timecode de départ) et panneau Aligner avec trois calques"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tc, panes, comp, units
def pose():
    with vue():
        for i in range(3): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); bpy.context.object.location.x = i * 2 - 3
        tc.apply(S(), 30000 / 1001); S().ak_tc_drop = True; S().ak_tc_start = tc.parse("01:00:00;00", S()) if False else 0
        for o in S().objects: o.select_set(o.type == "CURVE")
def ouvre():
    with vue(): bpy.ops.nemo_kit.comp_settings("INVOKE_DEFAULT")
def aligner(): panes.show(bpy.context, "Propriétés", "R")
def fini(): ok("reglages ouverts sans erreur", abs(S().render.fps / S().render.fps_base - 30000 / 1001) < 1e-3, S().render.fps_base)
deroule([pose, *[rien] * 4, shot("avant"), aligner, *[rien] * 6, shot("aligner"), lambda: ev(900, 700), rien, ouvre, rien, lambda: ev(905, 705), *[rien] * 6, shot("reglages"), esc, rien, fini])
