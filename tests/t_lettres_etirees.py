"""Animateurs de texte : Échelle X et Y, Étirement avec sa traînée. Mesuré sur les lettres, puis à l'image"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import fx, fx_pile, lettres_etirees as E, lettres_flou, reperes, text_prets as tp, text_range as tr
from bl_ext.user_default.nemo_kit.text_lu import SPEC, shown
compo(960, 540); C, T = bpy.context, reperes.T()
def neuf(body="MOTION", **props):
    for o in [o for o in sc.objects if o.type == "FONT"]: bpy.data.objects.remove(o)
    sc.frame_set(1); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = body; o.data.size = 1; o.data.align_x = "CENTER"; C.view_layer.update()
    if props: met(o, 1, props)
    return o
def met(o, n, props, **k):
    """L'animateur n, ajouté au besoin"""
    while len(tr.animators(o)) < n: fx.add(C, o, "texte")
    i = tr.animators(o)[n - 1][0]; tp.set_use(o, i, props)
    for a, v in k.items(): o[f"fx{i}_{a}"] = v
    for a, v in props.items(): fx.set_param(o, i, SPEC[a], v)
    fx.save(o, fx_pile.stack(o)); C.view_layer.update(); return i
def points(o, f=None):
    """{lettre: points}, et ce qui reste visible à chaque point"""
    if f is not None: sc.frame_set(f)
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); n = np.array([d.value for d in me.attributes["ak_l0"].data]); P = np.array([v.co[:] for v in me.vertices])
    V = np.array([d.value for d in me.attributes[E.RESTE].data]) if E.RESTE in me.attributes else None; aire = sum(p.area for p in me.polygons)
    e.to_mesh_clear(); return {int(i): P[n == i] for i in sorted(set(n))}, {int(i): V[n == i] for i in sorted(set(n))} if V is not None else None, aire
def boites(o, f=None): return {i: (*np.stack([p.min(0), p.max(0)])[:, :2].T.ravel(),) for i, p in points(o, f)[0].items()}
large, haute, mil = lambda b: b[1] - b[0], lambda b: b[3] - b[2], lambda b: (b[0] + b[1]) / 2
def pareil(a, b, t=.003): return a.keys() == b.keys() and max(abs(x - y) for k in a for x, y in zip(a[k], b[k])) < t
NU = boites(neuf(t_y=0))
# échelle dans un seul sens
A = boites(neuf(t_ex=200)); ok("Échelle X : deux fois plus large, même hauteur, sur place", all(abs(large(A[k]) / large(NU[k]) - 2) < .01 and abs(haute(A[k]) - haute(NU[k])) < .002 and abs(mil(A[k]) - mil(NU[k])) < .07 for k in A), A)
A = boites(neuf(t_ey=50)); ok("Échelle Y : deux fois moins haute, même largeur", all(abs(haute(A[k]) / haute(NU[k]) - .5) < .01 and abs(large(A[k]) - large(NU[k])) < .002 for k in A), A)
A = boites(neuf("I", t_ex=300, t_rot=90)); B = boites(neuf("I", t_y=0)); ok("dans le sens de la lettre, même tournée", abs(haute(A[0]) / large(B[0]) - 3) < .02 and abs(large(A[0]) / haute(B[0]) - 1) < .01, (A, B))
o = neuf("UN DEUX", t_ex=200); i = met(o, 1, {"t_ex": 200.0}, by=1); A = boites(o); B = boites(neuf("UN DEUX", t_y=0)); ok("mot par mot : le mot s'élargit d'un bloc", abs((A[1][1] - A[0][0]) / (B[1][1] - B[0][0]) - 2) < .02, (A, B))
for v in ({"t_ex": 100.0}, {"t_ey": 100.0}, {"t_tire": 0.0}): ok(f"{v} ne change rien", pareil(boites(neuf(**v)), NU))
# étirement
o = neuf(t_tire=200); A = boites(o); ok("Étirement : la gauche part de 200 pixels, la droite et la hauteur restent", all(abs(NU[k][0] - A[k][0] - 2) < .003 and all(abs(A[k][n] - NU[k][n]) < .003 for n in (1, 2, 3)) for k in A), A)
P, V, _a = points(o); x = P[0][:, 0]; ok("le bout est effacé, la lettre pleine à partir de 60 % de la traînée", all(abs(V[k].min()) < 1e-4 for k in V) and np.allclose(V[0], (x - x.min()) / 1.2, atol=1e-3) and V[0].max() > 1.5, (V[0].min(), V[0].max()))
nu = points(neuf("Z", t_y=0))[2]; o = neuf("Z", t_tire=300); a = points(o)[2]; b = boites(neuf("Z", t_y=0))[0]
ok("les traits restent droits : la surface grandit de la coupe fois la longueur", .1 < (a - nu) / 3 < haute(b) * .75, (a, nu))
A = boites(neuf(t_tire=200, t_tdir=90)); ok("Direction 90 : la traînée descend", all(abs(NU[k][2] - A[k][2] - 2) < .003 and abs(large(A[k]) - large(NU[k])) < .003 for k in A), A)
A = boites(neuf(t_tire=200, t_tdir=0)); ok("Direction 0 : elle part à droite", all(abs(A[k][1] - NU[k][1] - 2) < .003 and abs(A[k][0] - NU[k][0]) < .003 for k in A))
A = boites(neuf(t_tire=-200)); ok("négatif : dans l'autre sens", all(abs(A[k][1] - NU[k][1] - 2) < .003 for k in A))
o = neuf(t_tire=200, t_tfond=0); V = points(o)[1]; ok("sans fondu : pleine jusqu'au bout", all((v > 1).sum() > .6 * len(v) for v in V.values()))
o = neuf(t_tire=200); i = tr.animators(o)[0][0]; fx.set_param(o, i, SPEC["t_debut"], 50); A = boites(o); V = points(o)[1]; ok("la plage choisit les lettres qui s'étirent", all(abs(large(A[k]) - large(NU[k])) < .003 and V[k].min() == 1 for k in (0, 1, 2)) and all(large(A[k]) > large(NU[k]) + 1.9 for k in (4, 5)))
met(o, 2, {"t_tire": -200.0}); fx.set_param(o, tr.animators(o)[1][0], SPEC["t_debut"], 50); ok("deux animateurs opposés s'annulent", pareil(boites(o), NU))
ok("ses deux réglages se montrent sous elle", [q[0] for q in shown(o, i)][-3:] == ["t_tire", "t_tdir", "t_tfond"]); bpy.ops.nemo_kit.animator(do="UNPROP", i=i, key="t_tire"); ok("et partent avec elle", "t_tdir" not in [q[0] for q in shown(o, i)])
# mélangé au reste
o = neuf(t_tire=200, t_ech=50, t_rot=20, t_ry=40, t_opacite=50, t_x=100); ok("avec les autres propriétés", len(boites(o)) == 6)
o = neuf(t_tire=200, t_flou=15); A = boites(o); P, V, _a = points(o); ok("floue : la traînée s'efface aussi", o.modifiers[-1].name == lettres_flou.NOM and len(A) == 6 and all(v.min() < .05 and v.max() > 1 for v in V.values()), {k: (v.min(), v.max()) for k, v in V.items()})
o = neuf("AB CD\nE F", t_tire=100); ok("espaces et lignes", len(boites(o)) == 6, boites(o).keys())
o = neuf(t_y=30, t_rot=10); ok("un animateur d'avant garde sa pile d'avant", not [m.name for m in o.modifiers if any(s in m.name for s in ("Largeur", "Étirement", "Traînée"))] and E.RESTE not in [n.attribute_name for n in o.active_material.node_tree.nodes if n.type == "ATTRIBUTE"])
# à l'image
o = neuf("E", t_tire=300); o.data.size = 2; C.view_layer.update(); b = boites(o)[0]; q = rendu("etire"); u = lambda x: int(480 + x * 100)
col = lambda x: [q(u(x), y)[0] for y in range(270 + int(b[2] * 100) + 3, 270 + int(b[3] * 100) - 3)]
bout, corps = max(col(b[0] + .1)), col(b[0] + 2.2); ok("à l'image : effacée au bout, pleine ensuite, le fond entre les traits", bout < 90 and max(corps) > 245 and min(corps) < 10, (bout, max(corps), min(corps)))
ok("trois barres bien droites", len({sum((np.diff(np.array(col(x)) > 128)) != 0) for x in np.arange(b[0] + 1.9, b[0] + 2.9, .1)}) == 1)
