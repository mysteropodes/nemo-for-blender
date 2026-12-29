"""À l'écran : fenêtre d'export et file de rendu avec leurs choix, export direct qui remet les réglages"""
import os, sys, shutil; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import panes, renders
D = os.environ["S"] + "/out/exp_file"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D); P = {"t": 0}
def pose():
    bpy.context.preferences.addons[renders.__package__].preferences.rendu_fond = False      # ici, le rendu dans ce Blender ; l'autre est dans t_rendu_fond_ecran
    v = bpy.context.preferences.view; v.filebrowser_display_type = "SCREEN"; v.render_display_type = "NONE"
    with vue(): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT")
    S().frame_end = 6
def file():
    for k, q in (("a", "MP4"), ("b", "PRORES"), ("c", "WEBM"), ("d", "SOUND")): x = renders.add(S(), f"{D}/{k}", q)
    L = S().ak_rendus; L[0].quality = "RATE"; L[1].profile = "422_HQ"; L[1].size = "50"; L[2].size = "CUSTOM"; x.codec = "MP3"; panes.show(bpy.context, "Rendu", "R")
def ouvre(k, **q):
    def f():
        with vue(): bpy.ops.nemo_kit.export("INVOKE_DEFAULT", kind=k, **q)
    return f
def ferme():
    r = next(r for a in W().screen.areas if a.type == "FILE_BROWSER" for r in a.regions if r.type == "WINDOW"); clic(r.x + r.width // 2, r.y + r.height // 2, "ESC")
def direct():
    P["g"] = renders._keep(S())
    with vue(): bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=D + "/direct", kind="H265", size="25", launch=True)
def attend():
    P["t"] += 1
    if renders._now and P["t"] < 200: Q.insert(0, attend)
Q = [pose, rien, rien, shot("avant"), file, *[rien] * 8, shot("file"), ouvre("PRORES", profile="422_LT", size="CUSTOM", width=1280), *[rien] * 14, shot("fenetre"), ferme, *[rien] * 6, direct, attend, rien, rien, rien, rien, rien,
     lambda: ok("export direct a l'ecran : fichier ecrit, reglages remis", os.path.exists(D + "/direct.mp4") and renders._keep(S()) == P["g"] and "ak_taille" not in S() and not renders._now, (os.listdir(D), P["t"], renders._now))]
deroule(Q)
