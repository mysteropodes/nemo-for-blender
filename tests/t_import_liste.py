"""La fenêtre Importer montre chaque genre de fichier que le kit sait ouvrir, et rien d'autre"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ecran import *
D = os.path.join(OUT, "vrac"); os.makedirs(D, exist_ok=True)
from bl_ext.user_default.nemo_kit import footage, comp
for e in (*footage.ALL, ".txt", ".docx"): open(os.path.join(D, "f" + e), "w").close()
comp.setup(S(), 1280, 720, 25, 4, (1, 1, 1), "2D")
def nav():
    with vue(): bpy.ops.nemo_kit.import_footage("INVOKE_DEFAULT", directory=D + os.sep)
def compte():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "FILE_BROWSER":
                a.spaces.active.params.directory = os.fsencode(D + os.sep); R["wa"] = w, a
def lit():
    w, a = R["wa"]
    with bpy.context.temp_override(window=w, area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
        bpy.ops.file.select_all(action="SELECT"); v = {os.path.splitext(f.name)[1] for f in bpy.context.selected_files}
    perdus = [e for e in footage.ALL if e not in v]
    ok("la fenetre montre tout ce qui s'importe", not perdus, (len(v), perdus)); ok("et rien d'autre", not v & {".txt", ".docx"}, v & {".txt", ".docx"})
lance([lambda: ev(900, 600), nav, rien, rien, compte, rien, rien, rien, lit, rien], .6)
