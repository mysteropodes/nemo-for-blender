"""Le trait qui tremble, sans fenêtre : l'aplat bouge avec son trait, même sur un calque de couleur ; le rythme, la reprise, une force animée, l'enlever"""
GARDE = "Encre|Trait qui tremble"                       # des noms de modificateurs, les mêmes dans les deux langues
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, couleur, paint, tremble as TR
compo(960, 540); sc.ak_2d = True; sc.frame_end = 40; C = bpy.context
t = np.linspace(0, 2 * np.pi, 60, endpoint=False); P = np.c_[np.cos(t) * 2, np.sin(t) * 1.5]
def dessin(nom="Dessin"):
    o = paint.new_layer(C, nom); dr = o.data.layers[0].frames[0].drawing; dr.add_strokes([60, 60, 2]); dr.set_types(type="POLY", indices=[0, 1, 2])
    for s, q in zip(dr.strokes, (P, P, np.array([(-4, -2), (4, -2)]))):
        for p, v in zip(s.points, q): p.position, p.radius, p.opacity = (*v, 0), .03, 1
    dr.strokes[0].material_index = 1; dr.strokes[0].cyclic = dr.strokes[1].cyclic = True; dr.tag_positions_changed(); anim2d.touch(o); return o
def lu(o, f):
    m = o.modifiers["Encre"]; was = m.show_viewport; m.show_viewport = False; sc.frame_set(f); g = o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry(); m.show_viewport = was; L = g.grease_pencil.layers[0].frames[0].drawing.strokes
    return [np.array([p.position[:2] for p in s.points]) for s in L], [np.array([p.radius for p in s.points]) for s in L]
def loin(Q):
    """De combien les points s'écartent de l'ovale de départ"""
    s = np.linspace(0, 2 * np.pi, 4000); E = np.c_[np.cos(s) * 2, np.sin(s) * 1.5]; return max(np.linalg.norm(E - q, axis=1).min() for q in Q)
o = dessin(); net = lu(o, 1)[0]; bpy.ops.nemo_kit.tremble(do="ALIVE"); L = {f: lu(o, f) for f in range(0, 14)}
ok("l'aplat bouge exactement comme son trait", all(np.allclose(L[f][0][0], L[f][0][1], atol=1e-6) for f in L)); e = max(loin(L[f][0][1]) for f in L) * 100; ok("la force est bien en pixels", 1.5 < e < 4.5, e)
pareil = lambda a, b: np.allclose(L[a][0][1], L[b][0][1], atol=1e-6); ok("un tremblé toutes les 2 images", pareil(2, 3) and not pareil(3, 4) and not pareil(4, 6)); ok("il reprend au bout de trois", pareil(2, 8) and not pareil(2, 6))
ok("un trait droit ondule aussi", len(L[2][0][2]) > 20 and np.ptp(L[2][0][2][:, 1]) > .005, (len(L[2][0][2]), np.ptp(L[2][0][2][:, 1]))); ok("l'épaisseur varie un peu", .001 < np.ptp(L[2][1][1]) < .012, np.ptp(L[2][1][1])); ok("le dessin lui-même n'a pas bougé", np.allclose([p.position[:2] for p in o.data.layers[0].frames[0].drawing.strokes[1].points], P, atol=1e-5))
ok("avant l'encre", [m.name for m in o.modifiers][-2:] == ["Trait qui tremble", "Encre"], [m.name for m in o.modifiers])
o["ak_tremble_force"] = 0.0; o.keyframe_insert('["ak_tremble_force"]', frame=0); o["ak_tremble_force"] = 20.0; o.keyframe_insert('["ak_tremble_force"]', frame=20); a, b = loin(lu(o, 0)[0][1]), loin(lu(o, 20)[0][1]); ok("la force s'anime", a < .01 < .06 < b, (a, b)); ok("son nom dans la timeline", timeline_nom('["ak_tremble_force"]') == "Tremblé : force" if "timeline_nom" in globals() else __import__("bl_ext.user_default.nemo_kit.tl_valeurs", fromlist=["x"]).name_of('["ak_tremble_force"]') == "Tremblé : force")
bpy.ops.nemo_kit.tremble(do="OFF"); ok("enlevé : le dessin est comme avant", not o.modifiers.get("Trait qui tremble") and not TR.on(o) and np.allclose(lu(o, 5)[0][1], net[1], atol=1e-6) and not [d for d in o.animation_data.drivers if "tremble" in d.data_path])
# avec un calque de couleur, posé avant ou après
sc.frame_set(0); sc.ak_pot.apart = True
for nom, avant in (("Avant", True), ("Après", False)):
    h = paint.new_layer(C, nom); dr = h.data.layers[0].frames[0].drawing; dr.add_strokes([60]); dr.set_types(type="POLY", indices=[0]); s = dr.strokes[0]; s.cyclic = True
    for p, v in zip(s.points, P): p.position, p.radius, p.opacity = (*v, 0), .03, 1
    dr.tag_positions_changed(); anim2d.touch(h); C.view_layer.objects.active = h
    if avant: bpy.ops.nemo_kit.tremble(do="WILD")
    bucket.pour(C, h, (0, 0)); c = couleur.mate(h)
    if not avant: C.view_layer.objects.active = c; bpy.ops.nemo_kit.tremble(do="WILD")
    T, F = lu(h, 4)[0][0], lu(c, 4)[0][0]; ec = max(np.linalg.norm(np.concatenate([T[:-1] + (T[1:] - T[:-1]) * k for k in np.linspace(0, 1, 9)]) - q, axis=1).min() for q in F); ok("tremblé posé " + nom.lower() + " la couleur : elle reste sous le trait", TR.on(h) and not TR.on(c) and ec < .05, ec)
bpy.ops.nemo_kit.tremble(do="OFF"); ok("enlevé des deux", not h.modifiers.get("Trait qui tremble") and not c.modifiers.get("Trait qui tremble"))
print("FIN")
