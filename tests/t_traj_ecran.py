"""Trajectoire et vitesse séparées, à la souris : Alt+glisser, F9, graphe de vitesse, déplacement entre deux clés, annulation."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
src = open(os.environ["R"] + "/tests/t_graphe.py").read().split("def cree()")[0]; exec(src)
from bl_ext.user_default.nemo_kit import motion_path as mp, traj
from bpy_extras.view3d_utils import location_3d_to_region_2d
g_src = open(os.environ["R"] + "/tests/t_graphe.py").read(); exec(g_src[g_src.index("def L():"):g_src.index("def nues()")])
o_ = lambda: O("Boite")
def ecr(x, y): r = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, A("VIEW_3D").spaces.active.region_3d, ((x - 960) / 100, (540 - y) / 100, 0)); return r.x + q.x, r.y + q.y
def gl(x0, y0, x1, y1, fin=True, **m): return geste(lambda: (lambda a, b: tire(*a, b[0] - a[0], b[1] - a[1], fin, **m))(ecr(x0, y0), ecr(x1, y1)))
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.12, .13, .2)); bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "Boite"; o.scale = (.4, .4, 1)
        for f, x, y in ((10, 300, 700), (40, 1000, 300), (80, 1600, 800)):
            S().frame_set(f); o.location = ((x - 960) / 100, (540 - y) / 100, 0); o.keyframe_insert("location", frame=f)
        for fc in traj.curves(o).values():
            for k in fc.keyframe_points: k.interpolation = "LINEAR"
        S().frame_set(25); bpy.ops.ed.undo_push(message="pose")
def pos(f): v = mp.at(o_(), mp.curves(o_()), f); return round(v.x * 100 + 960), round(540 - v.y * 100)
import numpy as np
def note(n): R[n] = np.array([b @ s.P for s in traj.model(o_()).segs for t in np.linspace(0, 1, 1500) for b in [np.array([(1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3])]])
def ecart(n): return round(max(float(np.hypot(*(R[n] - np.array(mp.at(o_(), mp.curves(o_()), f))[:2]).T).min()) for f in range(10, 81)), 4)
def toutes():
    for c in traj.curves(o_()).values():
        for k in c.keyframe_points: k.select_control_point = True
trois = (rien,) * 3
pas(esc, esc, cree, *trois, gl(1000, 300, 1000, 300 + 1) if False else rien, geste(lambda: [lambda: clic(*ecr(1000, 300)), rien]), gl(1000, 300, 1300, 300, alt=True), *trois,
    lambda: ok("Alt+glisser : chemin courbe, vitesse gardee", traj.on(o_()) and all(k.interpolation == "LINEAR" for k in traj.curves(o_())[0].keyframe_points) and pos(40) == (1000, 300), pos(40)), shot("courbe"), lambda: note("a"),
    toutes, lambda: touche("F9", D), *trois, lambda: ok("F9 : le chemin reste courbe", ecart("a") < .02 and traj.pace(o_(), 10.1) < .01 and traj.pace(o_(), 39.9) < .02, (ecart("a"), traj.pace(o_(), 10.1))), shot("f9"),
    lambda: touche("Z", D, oskey=True), *trois, lambda: ok("annuler F9", ecart("a") < .02 and traj.pace(o_(), 10.1) > .1, traj.pace(o_(), 10.1)), lambda: touche("Z", D, oskey=True, shift=True), *trois, lambda: ok("retablir", traj.pace(o_(), 10.1) < .01 and ecart("a") < .02),
    bascule, lambda: setattr(S(), "ak_graph_kind", "SPEED"), *trois, lambda: op("graph_fit", every=True), rien, shot("vitesse"), lambda: ok("une seule courbe de vitesse", len(L()) == 1, [l.name for l in L()]),
    geste(lambda: [lambda: clic(*P(L()[0].name, 40)), rien]), *trois, geste(lambda: tire(*H(L()[0].name, 40, 1), 6 * ppf(), 60)), *trois, lambda: ok("poignee de vitesse : forme intacte", ecart("a") < .02 and traj.pace(o_(), 40, 1) > .02, (ecart("a"), traj.pace(o_(), 40, 1))), shot("poignee"),
    lambda: touche("Z", D, oskey=True), *trois, lambda: setattr(S(), "ak_graph_kind", "VALUE"), *trois, lambda: op("graph_fit", every=True), rien, shot("valeurs"), bascule, *trois,
    # tirer le calque entre deux clés : nouvelle clé sur le chemin
    lambda: S().frame_set(25), rien, lambda: R.update(p=pos(25)), geste(lambda: (lambda p: tire(*ecr(*p), 60, 40))(pos(25))), *trois, lambda: ok("tirer le calque entre deux cles", len(mp.frames(mp.curves(o_()))) == 4 and abs(pos(25)[0] - o_().ak_x) < 2 and 40 < pos(25)[0] - R["p"][0] < 300, (R["p"], pos(25), o_().ak_x, mp.frames(mp.curves(o_())))), shot("ajout"),
    lambda: ok("rien d'autre n'a recu de cle", {fc.data_path for fc in T.curves_of(o_())} == {"location"}, {fc.data_path for fc in T.curves_of(o_())}),
    lambda: touche("Z", oskey=True), *trois, lambda: ok("annuler l'ajout", len(mp.frames(mp.curves(o_()))) == 3 and ecart("a") < .02, ecart("a")),
    # Échap pendant Alt+glisser sur un calque encore ancien
    gl(1000, 300, 1100, 500, False, alt=True), esc, *trois, lambda: ok("Echap rend le chemin", ecart("a") < .02 and pos(40) == (1000, 300), ecart("a")),
    toutes, lambda: op("trajectory", do="ROVE"), *trois, shot("flottante"), lambda: ok("cle flottante", traj.model(o_()).F[1] != 40 and ecart("a") < .02, traj.model(o_()).F),
    lambda: touche("SPACE"), *([rien] * 12), lambda: touche("SPACE"), rien, lambda: ok("lecture", True))
deroule(Q)
