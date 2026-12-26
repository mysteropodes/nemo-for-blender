"""L'export SVG à la main : le menu Exporter, le clic droit d'un calque, la recherche, la fenêtre de fichier, et le presse-papiers (remplacé ici : celui de la machine ne bouge pas)"""
import os, sys, shutil; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import export_svg, finder
GARDE = "Rond|Fond"                                     # les noms des calques se relisent dans le SVG
D = os.environ["S"] + "/out/exp_svg"; shutil.rmtree(D, ignore_errors=True); os.makedirs(D); VU = []
def pose():
    v = bpy.context.preferences.view; v.filebrowser_display_type = "SCREEN"; export_svg.put = lambda c, t: VU.append(t)
    with vue(): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, .3, .1)); bpy.context.object.name = "Fond carré"; bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="ELLIPSE"); bpy.context.object.name = "Rond"
def menu(n):
    def f():
        with vue(): print("MENU", n, bpy.ops.wm.call_menu("INVOKE_DEFAULT", name=n))
    return f
def ferme(): r = next(r for r in A("VIEW_3D").regions if r.type == "WINDOW"); x, y = r.x + r.width // 2, r.y + r.height // 2; ev(x, y); ev(x, y, "ESC", "PRESS"); ev(x, y, "ESC", "RELEASE")
def svg():
    with vue(): bpy.ops.nemo_kit.svg("INVOKE_DEFAULT", to="FILE")
def fenetre():
    a = next((a for a in W().screen.areas if a.type == "FILE_BROWSER"), None); ok("SVG… ouvre la fenêtre de fichier", a is not None)
    if a: q = a.spaces.active.active_operator.properties; ok("un nom en .svg est proposé", q.filepath.endswith(".svg") or a.spaces.active.params.filename.endswith(".svg"), a.spaces.active.params.filename); a.spaces.active.params.directory = D.encode(); R["nom"] = a.spaces.active.params.filename
def valide():
    a = next(a for a in W().screen.areas if a.type == "FILE_BROWSER")
    with bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW")): bpy.ops.file.execute()
def ecrit(): L = os.listdir(D); ok("fichier écrit par la fenêtre", any(f.endswith(".svg") for f in L), (L, S().get("ak_web_dit")))
def cherche():
    L = finder.CMDS; ok("la recherche connaît les deux commandes", sum(q[2] == "nemo_kit.svg" for q in L) == 2)
    with vue(): finder.run(bpy.context, next(q for q in L if q[2] == "nemo_kit.svg" and q[3]["to"] == "CLIP"))
def copie(): ok("Copier en SVG : le calque choisi, et lui seul", len(VU) == 1 and 'id="Rond"' in VU[0] and "Fond" not in VU[0], [v[:300] for v in VU])
def volet():
    with vue(): bpy.ops.nemo_kit.tool_show(name="web")
deroule([esc, pose, *[rien] * 6, menu("AK_MT_file"), *[rien] * 5, shot("menu_fichier"), ferme, *[rien] * 3, menu("AK_MT_export"), *[rien] * 5, shot("menu_exporter"), ferme, rien, rien, menu("AK_MT_layer"), *[rien] * 4, shot("menu_calque"), ferme, rien, rien, cherche, rien, rien, copie, volet, *[rien] * 6, shot("volet"), svg, *[rien] * 14, fenetre, shot("fenetre"), rien, valide, *[rien] * 8, ecrit], .12)
