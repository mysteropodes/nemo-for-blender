"""Nombres et noms selon la langue : point ou virgule, un seul nom par fenêtre, rien du nom de l'ancien onglet"""
GARDE = "Motion|After"
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, reperes, langue, viewer, graph, finder, skin
P = "." if langue.EN else ","
ok("nombre de la timeline", reperes.fr(950) == "950" + P + "0", reperes.fr(950)); ok("zéro sans signe", reperes.fr(-.01) == "0" + P + "0", reperes.fr(-.01)); ok("graphe", graph.number(12.34) == "12" + P + "3", graph.number(12.34)); ok("échelle, rotation", P in reperes.show("scale", 33.3) and P in reperes.show(units.ROT, 400.5), (reperes.show("scale", 33.3), reperes.show(units.ROT, 400.5)))
n = lambda o: o.get_rna_type().name
new, s = n(bpy.ops.nemo_kit.comp_new), n(bpy.ops.nemo_kit.comp_settings); names = [c[0] for c in finder.CMDS]
ok("nouvelle composition : même nom partout", new + "…" in names, new); ok("réglages : même nom partout", s + "…" in names, s)
ok("anglais", langue.LANGUE != "en" or (new, s) == ("New " + "Composition", "Composition " + "Settings"), (new, s))
ok("espace de travail", n(bpy.ops.nemo_kit.start).endswith("Motion") or langue.LANGUE != "fr" and n(bpy.ops.nemo_kit.start) == "Créer l'espace Motion", n(bpy.ops.nemo_kit.start))
D = json.load(open(os.path.join(os.path.dirname(langue.__file__), "en.json"), encoding="utf-8"))["py"]
k = "{0}   {1} " + "im."; ok("suivi : images traduites", D.get(k, "").endswith("frames"), D.get(k))
bad = [(a, b) for a, b in D.items() if "onglet After" in a or "« After »" in a or "After tab" in b or "“After”" in b]; ok("plus d'onglet After dans les textes", not bad, bad)
print("FIN")
