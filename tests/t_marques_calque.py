"""Marqueurs de calque : ils suivent leur calque partout, se lisent par les expressions et les scripts, et s'enregistrent"""
import os, sys
sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
from bl_ext.user_default.nemo_kit import marques_calque as Q, units, remap, scripts, expr_commandes, exprs, gestes_cles, apercu_fiche, tl_ops_cles, langue
C, NK, T = bpy.context, bpy.ops.nemo_kit, units.T()
compo(); sc = C.scene; sc.frame_start, sc.frame_end = 1, 100
def calque(n):
    NK.add_layer(kind="RECT"); o = C.object; o.name = n; return o
a, b = calque("A"), calque("B")
M = lambda o: [(m["f"], m["d"], m["t"]) for m in Q.of(o)]
T.pick(C, [a, b]); sc.frame_set(10); r = NK.layer_marker()
ok("un marqueur sur chaque calque choisi", M(a) == M(b) == [(10, 0, "")] and len(Q.chosen(C)) == 2, (r, M(a), M(b)))
ok("aucun sur la compo", len(sc.timeline_markers) == 0)
NK.layer_marker_edit(layer="A", frame=10, said="hop", long=5)
ok("commentaire et durée, les autres intacts", M(a) == [(10, 5, "hop")] and M(b) == [(10, 0, "")], M(a))
Q.add(a, 40, "fin"); NK.layer_marker_edit(layer="A", frame=40, place=30)
ok("changer sa place", M(a) == [(10, 5, "hop"), (30, 0, "fin")], M(a))
Q.choose(a, 30); NK.layer_marker_tint(index=3); ok("une étiquette de couleur, sur lui seul", Q.at(a, 30)["c"] == 3 and Q.at(a, 10)["c"] is None)
NK.layer_marker_color(color=(.2, .4, .6)); ok("une couleur libre", Q.at(a, 30)["c"] == [.2, .4, .6], Q.at(a, 30))
f0 = apercu_fiche.fiche(a, 1, 5).fixe; Q.add(a, 50); ok("la mémoire d'aperçu n'est pas jetée pour un marqueur", apercu_fiche.fiche(a, 1, 5).fixe == f0); Q.put(a, Q.of(a)[:2])
a.ak_duree = True; T.set_span(a, 5, 60)
T.move_span(a, 7, True); ok("déplacer le calque : ils suivent", M(a) == [(17, 5, "hop"), (37, 0, "fin")] and M(b) == [(10, 0, "")], M(a))
T.set_span(a, 20, 60); ok("couper le calque : ils restent", [m[0] for m in M(a)] == [17, 37]); T.set_span(a, 12, 67)
T.pick(C, [a]); NK.duplicate(); n = C.object; ok("dupliquer : la copie a les siens", n != a and M(n) == M(a), (n.name, M(n)))
T.move_span(n, 3, True); ok("et ils sont à elle", M(n)[0][0] == 20 and M(a)[0][0] == 17); bpy.data.objects.remove(n)
T.pick(C, [a]); remap.stretch(C, [a], 2); ok("étirer à 200 % : places et durées doublent", M(a) == [(22, 10, "hop"), (62, 0, "fin")], M(a))
remap.stretch(C, [a], .5); ok("et reviennent", M(a) == [(17, 5, "hop"), (37, 0, "fin")], M(a))
T.pick(C, [a]); X = tl_ops_cles.stops(C, [a]); ok("J et K s'y arrêtent", {17, 37} <= X, X)
gestes_cles.time_offset(C, 30, 10); ok("ajouter du temps à l'image 30", [m[0] for m in M(a)] == [17, 47], M(a)); gestes_cles.time_offset(C, 40, -10)
ok("puis en retirer", [m[0] for m in M(a)] == [17, 37], M(a))
# ---- expressions
sc.frame_set(1); expr_commandes.put(a, "rotation_euler", "marker.key(1).time * 100"); C.view_layer.update()
import math
v = lambda: round(math.degrees(abs(a.evaluated_get(C.evaluated_depsgraph_get()).rotation_euler.z)))
ok("expression : marker.key(1).time", v() == 64, v())
expr_commandes.put(a, "rotation_euler", 'thisComp.layer("A").marker.key("hop").duration * 100 + marker.numKeys'); C.view_layer.update(); ok("commentaire, durée, nombre", v() == 22, v())
expr_commandes.put(a, "rotation_euler", "marker.nearestKey(time).time * 100"); T.move_span(a, 5, True); C.view_layer.update()
ok("déplacé, l'expression le suit", v() == 84, v()); expr_commandes.put(a, "rotation_euler", ""); T.move_span(a, -5, True)
# ---- un script d'After
T.pick(C, [a])
r = scripts.launch("/tmp/marques.jsx", code='var l = app.project.activeItem.selectedLayers[0], p = l.property("Marker"), m = new MarkerValue("script"); m.duration = .4; p.setValueAtTime(2, m); p.removeKey(1); l.comment = p.numKeys + " " + p.keyValue(2).comment + " " + p.keyTime(2);')
ok("un script d'After les lit et les pose", M(a) == [(37, 0, "fin"), (51, 10, "script")], (M(a), str(getattr(r, "error", ""))[:200]))
ok("toujours aucun sur la compo", len(sc.timeline_markers) == 0)
# ---- supprimer, enregistrer
Q.choose(a, 37); NK.erase(); ok("Suppr retire le marqueur choisi, pas le calque", M(a) == [(51, 10, "script")] and "A" in bpy.data.objects, M(a))
p = os.path.join(OUT, "marques.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); bpy.ops.wm.open_mainfile(filepath=p)
a = bpy.data.objects["A"]; ok("enregistré avec le projet", M(a) == [(51, 10, "script")], M(a))
Q.put(a, []); ok("plus un : rien ne reste dans le calque", Q.KEY not in a)
