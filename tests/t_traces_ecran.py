"""Panneau des tracés, liste de choix, menu d'attache et timeline, à l'écran"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx, follow
act = lambda: bpy.context.view_layer.objects.active
def pose():
    with vue(): bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.add_layer(kind="RECT"); act().name = "Chemin"; bpy.ops.nemo_kit.fx_add(kind="stroke"); bpy.ops.nemo_kit.fx_add(kind="trim"); o = act(); o["fx2_fin"] = 60.0; o.update_tag(); bpy.ops.ed.undo_push(message="p")
def attache():
    with vue(): bpy.ops.nemo_kit.attach(where="1", new="ARROW")
def glisse():
    a = act(); a.ak_x += 40
def boole():
    with vue(): bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.nemo_kit.fx_add(kind="boole"); bpy.ops.nemo_kit.fx_add(kind="zigzag")
def menu(n):
    def f():
        with vue(): bpy.ops.wm.call_menu(name=n)
    return f
def liste():
    with vue(): bpy.ops.nemo_kit.fx_choice("INVOKE_DEFAULT", i=1, key="mode")
Q = [esc, pose, rien, rien, rien, shot("reduire"), attache, rien, rien, rien, shot("fleche"), lambda: ok("la flèche porte l'effet Suivre un tracé", [k for _i, k, _o in fx.stack(act())] == ["follow"] and act().constraints.get("AK Suivre")),
  glisse, rien, shot("fleche_ecart"), menu("AK_MT_attach"), rien, rien, shot("menu"), esc, rien, boole, rien, rien, liste, rien, rien, shot("choix"), esc, rien, lambda: ok("sans calque choisi : rien ne disparaît", True), menu("AK_MT_effects"), rien, rien, shot("effets"), esc]
deroule(Q)
