"""La case de Blender : la taille d'un bouton carré, en pixels.
Blender l'arrondit : à 129 %, elle fait 25 pixels et non 25,8. Qui réserve ou cherche une place dans un volet compte avec elle, sinon l'écart grandit à chaque ligne."""
import bpy


def case():
    s = bpy.context.preferences.system
    return int(18 * (s.ui_scale or 1) + .5) + 2 * max(1, round(s.pixel_size))      # échelle nulle dans un Blender sans fenêtre au profil neuf
