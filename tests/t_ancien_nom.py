"""Un projet et des réglages d'After Kit (0.5) restent bons dans Nemo Kit"""
import sys, os, json, shutil, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import ancien_nom as A, fx, fx_geo
compo(400, 300); [bpy.data.node_groups.new("Nemo Kit – " + n, "GeometryNodeTree") for n in ("flou v3", "compo")]
G = [g for g in bpy.data.node_groups if g.name.startswith("Nemo Kit")]; N = [g.name for g in G]; ok("groupes au nouveau nom", len(G) > 0, N)
for g in G: g.name = "After Kit" + g.name[8:]
A.projects(); ok("anciens groupes renommés", sorted(g.name for g in G) == sorted(N), [g.name for g in G])
p = bpy.utils.extension_path_user(A.__package__, create=True); old = os.path.join(os.path.dirname(p), "after_kit"); side = p + "_test"
if not os.path.exists(old):
    os.rename(p, side); os.makedirs(old + "/prereglages")
    json.dump({"b": [{"op": "after_kit.find"}]}, open(old + "/barres.json", "w")); open(old + "/prereglages/x.json", "w").write("{}")
    A._files(); ok("réglages repris", json.load(open(p + "/barres.json")) == {"b": [{"op": "nemo_kit.find"}]} and os.path.isfile(p + "/prereglages/x.json")); ok("anciens laissés en place", os.path.isfile(old + "/barres.json"))
    shutil.rmtree(p); shutil.rmtree(old); os.rename(side, p)
print("FIN")
