"""Un projet rouvert dans un Blender neuf rend au pinceau sa taille, son opacité et sa couleur ; un vieux projet ne lui fait rien"""
import os, subprocess, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import brosses, paint, pinceau_garde as pg, tools
F = [os.path.join(OUT, f"pinceau_{n}.blend") for n in ("garde", "vieux")]; B = bpy.context.window_manager.ak_brosse
def tenu(): b = brosses._brush(); return [B.taille, B.force, *(round(v, 2) for v in b.color[:3])]
def pinceau(taille, force, col): B.taille, B.force, brosses._brush().color = taille, force, col


if "--relit" in sys.argv:                               # le Blender neuf : ce qu'il lit, écrit pour l'autre. Le vieux d'abord : Blender garde un pinceau réglé jusqu'à sa fermeture
    for f in F[::-1]: bpy.ops.wm.open_mainfile(filepath=f); print("LU", os.path.basename(f), *tenu(), *((tools.set_brush("gp_draw", "Eraser Hard"), [B.taille])[1]), flush=True)
else:
    compo(480, 270, (1, 1, 1)); ok("un projet sans dessin : rien n'est noté", (pg._saving(), pg.KEEP not in bpy.context.scene)[1])
    o = paint.new_layer(bpy.context); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); usine = tenu(); ok("le pinceau vient de la bibliothèque de Blender", brosses._brush() in pg.liens(), usine)
    bpy.app.handlers.save_pre.remove(pg._saving); bpy.ops.wm.save_as_mainfile(filepath=F[1]); bpy.app.handlers.save_pre.append(pg._saving)
    voulu = [37, 45, .1, .2, .8]; pinceau(37, 45, (.1, .2, .8)); ok("réglé", tenu() == voulu, tenu()); bpy.ops.wm.save_as_mainfile(filepath=F[0])
    tools.set_brush("gp_draw", "Eraser Hard"); B.taille = 88; tools.set_brush("gp_draw", "Pencil"); bpy.ops.wm.save_mainfile()
    pinceau(90, 100, (1, 0, 0)); bpy.ops.wm.open_mainfile(filepath=F[0]); ok("rouvert tout de suite", tenu() == voulu, tenu())
    r = subprocess.run([bpy.app.binary_path, "--background", "--python", os.path.abspath(__file__), "--", "--relit"], capture_output=True, encoding="utf-8", errors="replace", timeout=200).stdout
    L = {q.split()[1]: [float(v) for v in q.split()[2:]] for q in r.splitlines() if q.startswith("LU ")}
    ok("dans un Blender neuf", L.get("pinceau_garde.blend", [])[:5] == voulu, L or r[-800:]); ok("la gomme aussi, dès qu'on la prend", L.get("pinceau_garde.blend", [])[5:] == [88], L)
    ok("un vieux projet laisse le pinceau comme il est", L.get("pinceau_vieux.blend", [])[:5] == usine, L)
print("FIN")
