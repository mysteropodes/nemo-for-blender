"""Copier l'image affichée : ce que reçoit le presse-papiers est l'image de la compo. Sans presse-papiers d'images, le kit le dit"""
import sys, os, shutil, subprocess; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import copie_image as K, finder
C, A = bpy.context, bpy.ops.nemo_kit
compo(160, 90, (0, 0, 1)); A.add_layer(kind="ELLIPSE", color=(1, .5, 0)); C.object.scale = (.2, .2, 1); S = C.scene; im = S.render.image_settings
S.render.filepath = OUT + "/autre"; im.file_format = "OPEN_EXR"; S.render.resolution_percentage = 50; S.eevee.taa_render_samples = 1
garde = lambda: (S.render.filepath, im.file_format, im.color_mode, S.render.resolution_percentage, S.render.film_transparent)
avant, vues, vrai = garde(), [], K.gives


def lit(p):
    i = bpy.data.images.load(p, check_existing=False); w, h = i.size; q = lambda x, y: tuple(round(v, 2) for v in i.pixels[(y * w + x) * 4:(y * w + x) * 4 + 4])
    out = (w, h), q(2, 2), q(w // 2, h // 2); bpy.data.images.remove(i); return out


def note(_c, p): vues.append(lit(p)); return True


K.gives = note; n = len(bpy.data.images)
r = A.copy_frame(); ok("copiée à la taille de la compo, son fond compris", r == {"FINISHED"} and vues[0][0] == (160, 90) and vues[0][1][2] > .9 and vues[0][1][3] == 1 and vues[0][2][0] > .9, vues)
A.copy_frame(alpha=True); ok("fond transparent", vues[1][1][3] == 0 and vues[1][2][3] == 1, vues[1])
ok("les réglages de rendu reviennent", garde() == avant, garde()); ok("aucune image ne reste dans le projet", len(bpy.data.images) - n <= 1, [i.name for i in bpy.data.images])      # le résultat de rendu de Blender
K.gives = lambda *_a: False; r = A.copy_frame(); ok("sans presse-papiers d'images : rien n'est copié, et c'est dit", r == {"CANCELLED"})
K.gives = vrai; ok("la recherche la trouve", sum(c[2] == "nemo_kit.copy_frame" for c in finder.CMDS) == 2)
if sys.platform.startswith("linux") and shutil.which("xclip"):
    r = A.copy_frame(); p = OUT + "/colle.png"; open(p, "wb").write(subprocess.run(["xclip", "-selection", "clipboard", "-t", "image/png", "-o"], capture_output=True).stdout)
    ok("le vrai presse-papiers rend la même image", r == {"FINISHED"} and lit(p) == vues[0], lit(p) if os.path.getsize(p) else "vide")
