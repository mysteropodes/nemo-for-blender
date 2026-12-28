"""Un projet et des réglages d'After Kit (0.5) restent bons dans Nemo Kit ; un projet fait dans un Blender anglais se retrouve dans les deux langues"""
GARDE = "Marionnette|Trait qui tremble|Dessin au curseur|Remplissage"      # des noms de modificateurs : les mêmes dans les deux langues
import sys, os, json, shutil, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import ancien_nom as A, fx, fx_geo, fx_turn, puppet, tremble
compo(400, 300); [bpy.data.node_groups.new("Nemo Kit – " + n, "GeometryNodeTree") for n in ("flou v3", "compo")]
G = [g for g in bpy.data.node_groups if g.name.startswith("Nemo Kit")]; N = [g.name for g in G]; ok("groupes au nouveau nom", len(G) > 0, N)
for g in G: g.name = "After Kit" + g.name[8:]
A.projects(); ok("anciens groupes renommés", sorted(g.name for g in G) == sorted(N), [g.name for g in G])
# jusqu'à la 0.8.1, un Blender anglais enregistrait ces modificateurs traduits
ok("les modificateurs du kit portent leur nom français, même en anglais", (puppet.MOD, tremble.NAME, fx_turn.NAME) == ("Marionnette", "Trait qui tremble", "Dessin au curseur"), (puppet.MOD, tremble.NAME, fx_turn.NAME))
VIEUX = {"Puppet": "Marionnette", "Shaky line": "Trait qui tremble", "Fill": "Remplissage"}
o = bpy.data.objects.new("vieux", bpy.data.meshes.new("vieux")); sc.collection.objects.link(o); q = bpy.data.objects.new("à quelqu'un", o.data); sc.collection.objects.link(q)
for n in VIEUX: o.modifiers.new(n, "NODES").node_group = bpy.data.node_groups.new(f"Nemo Kit – {n} v16", "GeometryNodeTree"); q.modifiers.new(n, "NODES")
o.driver_add('modifiers["Shaky line"].show_viewport'); A.modifs()
ok("un projet fait en anglais : le kit retrouve ses modificateurs", [m.name for m in o.modifiers] == list(VIEUX.values()), [m.name for m in o.modifiers])
ok("… leurs pilotes suivent", [d.data_path for d in o.animation_data.drivers] == ['modifiers["Trait qui tremble"].show_viewport'], [d.data_path for d in o.animation_data.drivers])
ok("… et ceux qui ne sont pas au kit gardent leur nom", [m.name for m in q.modifiers] == list(VIEUX), [m.name for m in q.modifiers])
g = bpy.data.objects.new("dessin", bpy.data.grease_pencils.new("dessin")); sc.collection.objects.link(g); g.modifiers.new("Drawing Slider", "GREASE_PENCIL_TIME"); A.modifs(); ok("le dessin au curseur aussi", [m.name for m in g.modifiers] == ["Dessin au curseur"], [m.name for m in g.modifiers])
vrai = bpy.utils.extension_path_user; p = os.path.join(OUT, "ancien_nom", "nemo_kit"); old = os.path.join(os.path.dirname(p), "after_kit"); shutil.rmtree(os.path.dirname(p), ignore_errors=True)     # à part : sous Windows, le vrai dossier est pris par la police de l'habillage
os.makedirs(p); os.makedirs(old + "/prereglages"); bpy.utils.extension_path_user = lambda *_a, **_k: p
json.dump({"b": [{"op": "after_kit.find"}]}, open(old + "/barres.json", "w")); open(old + "/prereglages/x.json", "w").write("{}")
A._files(); ok("réglages repris", json.load(open(p + "/barres.json")) == {"b": [{"op": "nemo_kit.find"}]} and os.path.isfile(p + "/prereglages/x.json")); ok("anciens laissés en place", os.path.isfile(old + "/barres.json"))
bpy.utils.extension_path_user = vrai
v = bpy.context.preferences.view; garde = v.font_path_ui; F = os.path.join(os.path.dirname(A.__file__), "fonts", "Manrope-Regular.ttf"); v.font_path_ui = F; A._font(); q = v.font_path_ui
ok("la police quitte le dossier du kit : ouverte, elle empêcherait sa mise à jour sous Windows", q != F and "nemo_kit" in q and open(q, "rb").read() == open(F, "rb").read(), q); A._font(); ok("… une fois pour toutes", v.font_path_ui == q); v.font_path_ui = garde
print("FIN")
