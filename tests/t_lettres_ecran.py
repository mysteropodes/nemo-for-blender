"""Choisir des lettres pendant qu'on écrit et leur donner un style : à l'écran, avec le volet Texte, puis en sortant de l'écriture"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import cadres, text_noeuds, lettres as Y, lettres_choisies as H, peinture, texte_cadre
act = lambda: bpy.context.view_layer.objects.active
M = lambda: [f.material_index for f in act().data.body_format]
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.12, .13, .2)); bpy.ops.nemo_kit.add_layer(kind="TEXT"); o = bpy.context.object
        o.data.body = "Bonjour toi"; o.data.size = 2.0; bpy.ops.ed.undo_push(message="pose")
def edite():
    with vue(): bpy.ops.object.mode_set(mode="EDIT")
def debut():
    with vue(): bpy.ops.font.move(type="TEXT_BEGIN")
def dans(f):
    def g():
        with vue(): f()
    return g
W_ = lambda: bpy.context.window_manager
droite = lambda n: [lambda: touche("RIGHT_ARROW", shift=True)] * n
trois = (rien,) * 3
deroule([esc, esc, cree, *trois, edite, rien, debut, rien, *droite(3), *trois, lambda: ok("trois lettres choisies au clavier", bpy.context.mode == "EDIT_TEXT" and act().data.has_selection),
    dans(lambda: peinture.write(bpy.context, "FILL", (.95, .25, .1))), *trois, lambda: (act().update_from_editmode(), ok("elles sont peintes", M()[:4] == [1, 1, 1, 0], M())), shot("ecriture"),
    dans(lambda: setattr(W_(), "ak_lettres_z", 160)), *trois, shot("taille"), esc, *trois, *trois, lambda: ok("sorti : les nœuds dessinent", bpy.context.mode == "OBJECT" and Y.MOD in act().modifiers, [m.name for m in act().modifiers]), shot("sorti"), *trois, lambda: ev(900, 700), rien, lambda: ev(905, 705), *trois, shot("bouge"), lambda: ok("la matière reste celle du calque", act().active_material_index == 0 and act().active_material == act().data.materials[0] and act().modifiers["AK Lettres"].node_group is not None and text_noeuds.inputs(act().modifiers["AK Lettres"])["Matière"].value == act().data.materials[0]),
    lambda: ok("le cadre entoure les grandes lettres", cadres.box(act())[0].x < -5.2, (cadres.box(act())[0], tuple(act().bound_box[0]))),
    edite, rien, debut, rien, *trois, lambda: ok("on y revient : les couleurs se revoient", act().data.materials[1] is not None), esc, *trois,
    lambda: ok("rien de cassé", not skin._error, skin._error)])
