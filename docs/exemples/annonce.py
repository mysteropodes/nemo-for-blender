"""Une compo faite en Python avec les commandes du kit : un titre qui entre lettre par lettre, une carte qui glisse.
blender -b --python-exit-code 1 --python docs/exemples/annonce.py -- annonce.blend"""
import os
import sys
import bpy

O = bpy.ops.nemo_kit
O.comp_new(comp_name="Annonce", preset="16_9", rate="25", seconds=3, color=(.02, .02, .05))
s = bpy.data.scenes["Annonce"]
bpy.context.window.scene = s                            # sans fenêtre, la nouvelle compo ne s'ouvre pas toujours d'elle-même


def calque(genre, nom, couleur):
    """Le nouveau calque se pose au-dessus des autres, au centre, et reste choisi"""
    O.add_layer(kind=genre, color=couleur)
    o = bpy.context.object
    o.name = nom
    return o


carte = calque("RECT", "Carte", (.1, .3, 1))
carte.ak_sx = 60                                        # en %, comme à l'écran ; l'échelle Y suit
carte.ak_x = 400                                        # en pixels, depuis le coin haut gauche
carte.keyframe_insert("location", frame=0)
s.frame_set(25)                                         # d'abord aller à l'image : sur un calque déjà animé, changer ak_x pose une clé à l'image affichée
carte.ak_x = 1500
carte.keyframe_insert("location", frame=25)
O.ease(mode="BOTH")                                     # adoucit les clés du calque choisi

O.fx_add(kind="glow")                                   # premier effet du calque : ses réglages s'appellent fx1_…
for image, rayon in ((0, 90.0), (50, 5.0)):
    carte["fx1_rayon"] = rayon
    carte.keyframe_insert('["fx1_rayon"]', frame=image)

titre = calque("TEXT", "Titre", (1, 1, 1))
titre.data.body = "Bonjour"
titre.ak_y = 300
O.animate_text(style="UP", by="0", out="IN")            # lettre par lettre, en entrée
O.expr_text(path="rotation_euler", text="wiggle(2, 10)")

s.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sys.argv[sys.argv.index("--") + 1]))
