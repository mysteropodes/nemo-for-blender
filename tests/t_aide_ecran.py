"""Le menu Aide : « Aide en ligne » s'affiche et mène à la page de la langue de Blender. Le navigateur ne s'ouvre pas pendant l'essai"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import feedback, finder, langue
def menu():
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW")): bpy.ops.wm.call_menu(name="AK_MT_help")
def adresse():
    u = feedback.docs(); ok("adresse de l'aide", u == "https://mysteropodes.github.io/nemo-for-blender/" + ("" if langue.EN else "fr/"), u)
    ok("commande enregistrée", hasattr(bpy.types, "NEMO_KIT_OT_docs") or "docs" in dir(bpy.ops.nemo_kit)); ok("la recherche la trouve", "nemo_kit.docs" in open(finder.__file__, encoding="utf-8").read())
lance([rien, adresse, menu, rien, rien, shot("aide"), esc])
