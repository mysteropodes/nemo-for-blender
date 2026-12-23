"""Avec fenêtre : le dialogue au glisser-déposer, l'import, l'annulation, le navigateur de fichiers"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from ecran import *
F = os.path.join(OUT, "dessin.svg")
open(F, "w").write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><rect id="Ciel" width="1280" height="720" fill="#103060"/><g id="Maison"><rect id="Mur" x="400" y="300" width="400" height="300" fill="#e0a040"/><path id="Toit" d="M360 300L600 120L840 300z" fill="#b03020" stroke="white" stroke-width="8"/></g><text id="Titre" x="60" y="100" font-family="Arial" font-size="60" fill="white">Bonjour</text></svg>')
from bl_ext.user_default.nemo_kit import comp
comp.setup(S(), 1280, 720, 25, 4, (1, 1, 1), "2D")
def depose(**k):
    with vue(): bpy.ops.nemo_kit.import_footage("INVOKE_DEFAULT", directory=OUT, files=[{"name": "dessin.svg"}], **k)
nb = lambda: len([o for o in S().objects if o.get("ak_calque")])
def importe(): ok("Entrée importe", bpy.data.collections.get("dessin") is not None and nb() >= 4, nb()); R["n"] = nb()
def annule():
    with vue(): bpy.ops.ed.undo()
def annulee(): ok("annuler enlève tout l'import", nb() == 0 and bpy.data.collections.get("dessin") is None, nb())
def metrage():
    with vue(): bpy.ops.nemo_kit.import_footage("EXEC_DEFAULT", directory=OUT, files=[{"name": "dessin.svg"}], how="FOOTAGE"); ok("Métrage dans la fenêtre", nb() == 1, nb())
def navigateur():
    with vue(): bpy.ops.nemo_kit.import_footage("INVOKE_DEFAULT")
def deux():
    ok("le navigateur s'ouvre", any(a.type == "FILE_BROWSER" for w in bpy.context.window_manager.windows for a in w.screen.areas))
    for w in bpy.context.window_manager.windows:
        if any(a.type == "FILE_BROWSER" for a in w.screen.areas):
            for a in w.screen.areas:
                a.spaces.active.show_region_tool_props = True
            R["w"] = w
def capture():
    with bpy.context.temp_override(window=R["w"]): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2); bpy.ops.screen.screenshot(filepath=OUT + "/navigateur.png")
def valide(): simule(W(), type="RET", value="PRESS", x=W().width // 2, y=W().height // 2); simule(W(), type="RET", value="RELEASE", x=W().width // 2, y=W().height // 2)
lance([lambda: ev(900, 600), depose, rien, shot("dialogue"), valide, rien, rien, importe, shot("importe"), annule, rien, annulee, metrage, rien, shot("metrage"), navigateur, rien, rien, deux, rien, capture, rien], .6)
