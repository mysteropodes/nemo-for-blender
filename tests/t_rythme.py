"""Cases vides selon un rythme : leur place, ce qui les entoure, la durée qui change, et la pelure qui les saute"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import anim2d, cases, paint, pelure, rythme as R, tween as W, tween_lu
compo(960, 540); sc.ak_2d = True; sc.frame_end = 100; C = bpy.context; E = {k: c for k, _n, c in R.PACE}
ok("régulier", R.places(3, 12, E["LINEAR"]) == [3, 6, 9], R.places(3, 12, E["LINEAR"]))
L = R.places(4, 20, E["IN"]); G = [b - a for a, b in zip([0] + L, L + [20])]; ok("arrive doucement : les dessins ralentissent", G[-1] == max(G) and G[-1] > 2 * G[0], (L, G))
L = R.places(4, 20, E["OUT"]); G = [b - a for a, b in zip([0] + L, L + [20])]; ok("part doucement : l'inverse", G[0] == max(G) and G[0] > 2 * G[-1], (L, G))
L = R.places(3, 16, E["SOFT"]); ok("doux : pareil des deux côtés", L[1] == 8 and L[0] + L[2] == 16 and L[0] > 4, L)
ok("jamais deux sur la même image, jamais dehors", all(len(set(q)) == len(q) and q == sorted(q) and (not q or (q[0] >= 1 and q[-1] <= d - 1)) for c in E.values() for d in range(2, 30) for n in range(1, 40) for q in [R.places(n, d, c)]) and R.places(9, 5, E["HARD"]) == [1, 2, 3, 4], R.places(9, 5, E["HARD"]))
def neuf(K):
    o = paint.new_layer(C, "Dessin"); L = o.data.layers[0]; [L.frames.remove(f) for f in [q.frame_number for q in L.frames]]
    for k, x in K.items():
        dr = L.frames.new(k).drawing; dr.add_strokes([8])
        for j, p in enumerate(dr.strokes[0].points): p.position, p.radius, p.opacity = (x, j / 4, 0), .03, 1
        dr.tag_positions_changed()
    anim2d.touch(o); C.view_layer.objects.active = o; o.select_set(True); return o
K = lambda o: anim2d.keys(o)
o = neuf({0: 0, 12: 3, 20: 5}); sc.frame_set(3); bpy.ops.nemo_kit.pace("EXEC_DEFAULT", n=3, length=12, pace="LINEAR"); ok("trois cases vides entre deux poses", K(o) == {0: "FULL", 3: "EMPTY", 6: "EMPTY", 9: "EMPTY", 12: "FULL", 20: "FULL"} and sc.frame_current == 3, K(o))
sc.frame_set(7); bpy.ops.nemo_kit.pace("EXEC_DEFAULT", n=1, length=12, pace="LINEAR"); ok("depuis une case vide : on recommence l'intervalle", K(o) == {0: "FULL", 6: "EMPTY", 12: "FULL", 20: "FULL"}, K(o))
bpy.ops.nemo_kit.pace("EXEC_DEFAULT", n=3, length=16, pace="LINEAR"); ok("plus long : la suite recule", K(o) == {0: "FULL", 4: "EMPTY", 8: "EMPTY", 12: "EMPTY", 16: "FULL", 24: "FULL"}, K(o))
ok("la pelure saute les cases vides", pelure.shown(K(o), 8, 1, 1) == ([0], [16]) and pelure.shown(K(o), 8, 2, 2) == ([0], [16, 24]), pelure.shown(K(o), 8, 2, 2)); g = pelure.ghosts(K(o), 8, 1, 1, .5); ok("et Blender reçoit le bon compte", (g["ghost_before_range"], g["ghost_after_range"]) == (2, 2), g); ok("J et K s'y arrêtent encore", 8 in pelure.real(K(o)))
o = neuf({0: 0, 12: 3}); W.apply([(o, 0, 12)], {}); sc.frame_set(5); bpy.ops.nemo_kit.pace("EXEC_DEFAULT", n=2, length=12, pace="LINEAR"); W.check(o); ok("à la place des intermédiaires calculés, qui ne reviennent pas", K(o) == {0: "FULL", 4: "EMPTY", 8: "EMPTY", 12: "FULL"} and not tween_lu.read(o, 0)["step"], (K(o), tween_lu.read(o, 0)["step"]))
o = neuf({0: 0}); sc.frame_set(0); bpy.ops.nemo_kit.pace("EXEC_DEFAULT", n=3, length=8, pace="LINEAR"); ok("sans pose d'arrivée : sa case attend", K(o) == {0: "FULL", 2: "EMPTY", 4: "EMPTY", 6: "EMPTY", 8: "EMPTY"}, K(o))
o = neuf({}); r = bpy.ops.nemo_kit.pace("EXEC_DEFAULT", n=3); ok("sans dessin : rien", r == {"CANCELLED"} and not K(o), (r, K(o)))
print("FIN")
