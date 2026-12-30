"""Repères de la compo : couleur, pourcentage qui suit la taille, ce qu'une version d'avant y lit et y change"""
import json, os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import reperes_compo as R, rulers
NK = bpy.ops.nemo_kit
compo(1000, 500); s = bpy.context.scene; s["ak_guides"] = '[["x", 120], ["y", 40]]'
ok("un vieux projet : memes reperes, bleus, en pixels", rulers.guides(s) == [["x", 120], ["y", 40]] and all(q["couleur"] == R.BLEU and q["pc"] is None for q in R.tous(s)) and R.PLUS not in s)
NK.guide_edit("EXEC_DEFAULT", axis="x", unit="PC", percent=25, color=(1, 0, 0)); ok("nouveau, a 25 %", rulers.guides(s)[2] == ["x", 250] and R.tous(s)[2]["couleur"] == "FF0000" and R.dit(R.tous(s)[2]) == "X : 25 %", R.tous(s))
ok("une version d'avant lit sa place", json.loads(s["ak_guides"]) == [["x", 120], ["y", 40], ["x", 250]], s["ak_guides"])
s.render.resolution_x = 2000; ok("compo agrandie : le pourcentage suit, les pixels non", rulers.guides(s) == [["x", 120], ["y", 40], ["x", 500]], rulers.guides(s))
NK.guide_edit("EXEC_DEFAULT", index=2, axis="y", unit="PX", px=33.5, color=(0, 1, 0)); q = R.tous(s)[2]; ok("modifie : sens, pixels, couleur", (q["axe"], q["px"], q["pc"], q["couleur"]) == ("y", 33.5, None, "00FF00"), q)
q = R.neuf("y", 0, 10); ok("tire a la souris : reste en pourcentage, un dixieme pres", R.bouge(s, q, 166.6)["pc"] == 33.3 and R.bouge(s, q, 166.6, True)["pc"] == 35 and R.bouge(s, R.neuf("x", 0), 47, True)["px"] == 50, R.bouge(s, q, 166.6))
s["ak_guides"] = '[["y", 40], ["y", 33.5], ["x", 7]]'; L = R.tous(s); ok("retouche par une version d'avant : les couleurs restent aux bons", [q["couleur"] for q in L] == [R.BLEU, "00FF00", R.BLEU], L)
NK.guide_edit("EXEC_DEFAULT", index=0, axis="y", unit="PX", px=40, color=(1, 1, 0), every=True); ok("cette couleur pour tous", {q["couleur"] for q in R.tous(s)} == {"FFFF00"})
NK.guide_drop(index=1); ok("supprimer", rulers.guides(s) == [["y", 40], ["x", 7]], rulers.guides(s))
f = os.path.join(OUT, "r.blend"); bpy.ops.wm.save_as_mainfile(filepath=f); bpy.ops.wm.open_mainfile(filepath=f); s = bpy.context.scene; ok("enregistre et rouvert", [q["couleur"] for q in R.tous(s)] == ["FFFF00"] * 2)
NK.rulers(do="CLEAR"); ok("effacer : plus rien", rulers.guides(s) == [] and R.PLUS not in s)
s["ak_guides"] = "abime"; s["ak_reperes"] = '{"a": 1}'; ok("donnees abimees : pas de repere, pas d'erreur", R.tous(s) == [])
