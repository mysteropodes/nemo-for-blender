"""La fenêtre « Créer l'espace Motion » : ce qu'elle dit de ce qui change dans Blender"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import theme
P = bpy.context.preferences
def ouvre(): W().cursor_warp(700, 700); ev(700, 700); R["avant"] = P.system.use_region_overlap, P.view.show_splash, P.view.use_translate_interface; ctx = vue(); ctx.__enter__(); bpy.ops.nemo_kit.start("INVOKE_DEFAULT"); ctx.__exit__(None, None, None)
def reglages():
    """L'habillage ne touche ni au chevauchement des volets, ni à l'écran d'accueil, ni à la traduction"""
    s, v = P.system, P.view; garde = [(s, "use_region_overlap"), (v, "show_splash"), (v, "use_translate_interface"), (v, "use_translate_tooltips"), (v, "use_translate_reports")]; avant = [getattr(*q) for q in garde]
    for (o, k), a in zip(garde, avant): setattr(o, k, not a)
    theme.restore(); theme.apply(); ok("l'habillage ne touche qu'aux couleurs, à la police et aux bordures", [getattr(*q) for q in garde] == [not a for a in avant], [getattr(*q) for q in garde]); theme.restore(); ok("ni le retour à l'apparence d'avant", [getattr(*q) for q in garde] == [not a for a in avant])
    for (o, k), a in zip(garde, avant): setattr(o, k, a)
    theme.apply()
deroule([esc, esc, ouvre, *[rien] * 8, shot("depart"), esc, *[rien] * 5, reglages, rien, lambda: ok("dessin sans erreur", not skin._error, skin._error)])
