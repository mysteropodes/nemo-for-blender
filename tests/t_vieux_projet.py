"""Un projet enregistré par la 0.8.6 garde son image : expressions et tracés animés que la 0.8.7 calcule autrement.
vieux_087.blend vient du code de la 0.8.6, avec ce qu'il affichait à cinq images dans le texte « attendu »"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import json
bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "vieux_087.blend"))
from bl_ext.user_default.nemo_kit import explode, expr_actif, expr_commandes as EC, expr_notes, exprs, pen_points as pp, renommer, trace, units, workarea
T = units.T(); C = bpy.context; O = bpy.data.objects; sc = C.scene; TXT = expr_notes.TEXT
VU = {int(f): d for f, d in json.loads(bpy.data.texts["attendu"].as_string()).items()}
def a_l_image(f): sc.frame_set(f); C.view_layer.update()
def lit(o): return [o.data.body if o.type == "FONT" else [round(v, 4) for v in o.matrix_world.translation], len(o.data.splines) if o.type == "CURVE" else 0]
def ecarts(sauf=()):
    out = []
    for f, d in VU.items():
        a_l_image(f); out += [(f, n, v, lit(O[n])) for n, v in d.items() if n not in sauf and lit(O[n]) != v]
    return out
def refait():
    """Oublie tous les résultats, comme à l'ouverture sur un autre ordinateur"""
    for D in (exprs._deps, exprs._sig, exprs._res): D.clear()
    exprs.settle(sc)
def place(n): return [round(v, 2) for v in exprs.out(O[n], "location", exprs.post(O[n], "location", sc.frame_current))][:2]
def ecrit(n, p="location"): t = expr_notes.rec(O[n], p)["t"]; EC.put(O[n], p, t + " "); C.view_layer.update()

ok("ouvert : la même image qu'avec la 0.8.6", sc.name == "Vieux" and len(VU) == 5 and not ecarts(), ecarts()[:4])
refait(); ok("expressions recalculées : la même image", len(exprs._res) >= 6 and not ecarts(), ecarts()[:4])
workarea.again(sc); renommer.follow({"Personne": "Rien"}, list(sc.objects)); ok("refaites par le kit : la même image", not ecarts() and not any("v" in r for o in sc.objects for r in expr_notes.recs(o).values()), ecarts()[:4])
EC.put(O["nombre"], "location", expr_notes.rec(O["nombre"], "location")["t"]); ok("validée sans rien changer : la même image", not ecarts(), ecarts()[:4])
a_l_image(1); T.pick(C, [O["nombre"]]); bpy.ops.nemo_kit.duplicate(); d = C.object; exprs.settle(sc); ok("un calque dupliqué garde le calcul de son modèle", d != O["nombre"] and "v" not in expr_notes.rec(d, "location") and place(d.name) == place("nombre") != [3, 0], (d.name, place(d.name))); bpy.data.objects.remove(d); refait()
F = bpy.data.filepath; G = OUT + "/vieux.blend"; bpy.ops.wm.save_as_mainfile(filepath=G); bpy.ops.wm.open_mainfile(filepath=G); C = bpy.context; O = bpy.data.objects; sc = C.scene; ok("réenregistré par la 0.8.7 et rouvert : la même image", not ecarts(), ecarts()[:4])

# ---- écrite de nouveau, l'expression prend les calculs corrigés ; les autres ne bougent pas
a_l_image(1); neuves = {"nombre": [3, 0], "indice": [11, 201], "retour": [-3, -4], "fonction": [7, 7], "teinte": [50, 0]}
for n, v in neuves.items(): ecrit(n); ok("modifiée, elle compte juste : " + n, place(n) == v and expr_notes.rec(O[n], "location")["v"] == expr_actif.JUSTE, place(n))
ecrit("rang"); ecrit("calque"); ok("modifiées, elles lisent la compo nommée", "err" not in expr_notes.rec(O["calque"], "location") and place("rang") == [10, 0], (expr_notes.rec(O["calque"], "location"), place("rang")))
for n, t in (("code", "00:00:01:01"), ("guillemets", "l’été “de” 1990"), ("apostrophe", "l’été")): ecrit(n, TXT); a_l_image(1); ok("modifié, le texte est juste : " + n, O[n].data.body == t, O[n].data.body)
touches = {*neuves, "rang", "calque", "code", "guillemets", "apostrophe"}; ok("le reste n'a pas bougé", not ecarts(touches), ecarts(touches)[:4])
a, b = O["nombre"], O["sain"]; EC.put(b, "location", 'thisComp.layer("nombre").position + [1, 0]'); EC.put(O["Ici"], "location", 'comp("Autre").numLayers + [0, 0]'); a_l_image(2); refait(); ok("une ancienne et une neuve se lisent sans se mélanger", place("sain") == [4, 0] and place("Ici") == [3, 0], (place("sain"), place("Ici")))

# ---- le tracé : seules les clés écrites depuis gardent leur contour en trop
o = O["Trace"]; N = lambda f: (a_l_image(f), len(o.data.splines))[1]
ok("ancien tracé : le contour en trop part aussitôt", [N(f) for f in (1, 6, 11, 21, 26, 31)] == [1, 1, 1, 1, 1, 1] and trace.TIENT not in o, [N(f) for f in (1, 6, 11, 21, 26, 31)])
a_l_image(21); P = pp.read(o.data); Q = pp.read(o.data)
for q in Q[0]["pts"]:
    for v in q[:3]: v.x += 2
pp.write(o.data, P + Q); trace.key(o, 21); L = [N(f) for f in (1, 6, 11, 21, 26, 30, 31)]
ok("clé modifiée : son contour attend la suivante, les anciennes clés gardent leur image", L == [1, 1, 1, 2, 2, 2, 1], L)
a_l_image(6); trace.key(o, 6); L = [N(f) for f in (1, 4, 6, 8, 26)]; ok("clé ajoutée au milieu d'un ancien passage : rien ne saute", L == [1, 1, 1, 1, 2], L)
bpy.ops.wm.save_as_mainfile(filepath=G); bpy.ops.wm.open_mainfile(filepath=G); C = bpy.context; O = bpy.data.objects; sc = C.scene; o = O["Trace"]; L = [N(f) for f in (1, 6, 21, 26, 31)]; ok("enregistré et rouvert : pareil", L == [1, 1, 2, 2, 1] and place("nombre") == [3, 0], L)

# ---- la compo que lisait une expression n'est plus là : les autres se calculent quand même
from bl_ext.user_default.nemo_kit import comp
comp.drop_scene(bpy.data.scenes["Autre"]); refait(); EC.put(O["indice"], "location", "[30, 40]"); refait(); ok("compo supprimée : son expression le dit, les autres marchent", "err" in expr_notes.rec(O["nombre"], "location") and place("indice") == [30, 40], (expr_notes.rec(O["nombre"], "location"), place("indice")))
