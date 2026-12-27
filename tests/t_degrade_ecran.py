"""Le dégradé à étapes à l'écran : la bande dans Propriétés et Options d'effet, un repère tiré à la souris, le retour en arrière"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx_degrade as D, fx_degrade_ui as U, panes, tools
o = lambda: bpy.context.object
def proprietes(): panes.show(bpy.context, "Propriétés", "R")      # un essai d'avant peut avoir laissé un autre onglet devant
def monte():
    with vue(): bpy.ops.nemo_kit.tool_twice(tool="STAR"); tools.write_shape(o().data, "STAR", 9, 9); bpy.ops.nemo_kit.degrade_kind(to="LINE", part=1); bpy.ops.ed.undo_push(message="monté")
def volet():
    with vue(): bpy.ops.nemo_kit.show_effects()
def repere():
    e = U.ramp(1).elements[1]; e.position = .25; e.color = (0, 1, .2, 1)      # ce que fait la souris sur la bande
    for a in W().screen.areas: a.tag_redraw()
def retour():
    with vue(): bpy.ops.ed.undo()
def contour():
    o().ak_line_on = True; o().ak_line_width = 40
    with vue(): bpy.ops.nemo_kit.degrade_kind(to="FLAT", part=1); bpy.ops.nemo_kit.degrade_kind(to="RING", part=2)
deroule([esc, proprietes, rien, monte, rien, rien, rien, lambda: ok("la bande existe après un dessin du volet", U.ramp(1) is not None and U.near(U.drawn(1), D.read(o(), 1))), shot("un"),
         repere, rien, rien, rien, lambda: ok("tirer un repère règle le calque", abs(o()["fx1_p2"] - 25) < .1 and o()["fx1_c2"][1] > .9, (o()["fx1_p2"], list(o()["fx1_c2"]))), shot("deux"),
         volet, rien, rien, rien, shot("trois"), contour, rien, rien, shot("quatre"), lambda: ok("chacun son dégradé", U.on(o(), 1) is None and U.on(o(), 2)[2] and o().ak_line_on)])
