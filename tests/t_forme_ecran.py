"""Étoile dans la vue : ses branches et ses rayons se règlent dans les Propriétés, puis une clé pose l'effet"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
def monte():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="STAR") if "STAR" in str(bpy.ops.nemo_kit.add_layer.get_rna_type().properties["kind"].enum_items.keys()) else bpy.ops.nemo_kit.tool_twice(tool="STAR")
    bpy.context.object.ak_forme_n = 7; bpy.context.object.ak_forme_creux = 55
def cle():
    with vue(): bpy.ops.nemo_kit.forme_chrono(key="branches")
def effets():
    with vue(): bpy.ops.nemo_kit.show_effects()
o = lambda: bpy.context.object
deroule([esc, monte, rien, rien, shot("un"), lambda: ok("sept branches dans le tracé", len(o().data.splines[0].bezier_points) == 14), cle, rien, rien, effets, rien, rien, shot("deux"),
         lambda: ok("la clé est posée", o().ak_forme_n == 7 and bool(T.curves_for(o(), T and __import__("bl_ext.user_default.nemo_kit.fx_pile", fromlist=["path"]).path(1, "branches"))))])
