"""Animateurs de texte : bascule en 3D, profondeur, flou lettre par lettre et lettres au hasard. Mesuré sur les lettres, sans rendu"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import fx, fx_pile, lettres as Y, lettres_flou, lettres_hasard as H, reperes, text_prets as tp, text_range as tr, text_vertical, units
from bl_ext.user_default.nemo_kit.text_lu import SPEC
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
def boites(o, f=None):
    """{lettre: (x0, x1, y0, y1, épaisseur)}"""
    if f is not None: sc.frame_set(f)
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); n = np.array([d.value for d in me.attributes["ak_l0"].data]); P = np.array([v.co[:] for v in me.vertices]); r = {}
    for i in sorted(set(n)): a, b = P[n == i].min(0), P[n == i].max(0); r[int(i)] = (a[0], b[0], a[1], b[1], b[2] - a[2])
    e.to_mesh_clear(); return r
large, haute, mil = lambda b: b[1] - b[0], lambda b: b[3] - b[2], lambda b: (b[0] + b[1]) / 2
def pareil(a, b, t=.003): return a.keys() == b.keys() and max(abs(x - y) for k in a for x, y in zip(a[k][:4], b[k][:4])) < t
o = neuf(t_y=0); NU = boites(o)
# bascule
A = boites(neuf(t_ry=60)); ok("Rotation Y : chaque lettre se resserre sur son milieu, un peu plus à gauche, vue de biais", all(.36 < large(A[k]) / large(NU[k]) < .64 and abs(mil(A[k]) - mil(NU[k])) < .06 for k in (0, 1, 2, 4, 5)), [large(A[k]) / large(NU[k]) for k in A])
A = boites(neuf(t_rx=60)); ok("Rotation X : elle s'aplatit, sa largeur reste", all(.4 < haute(A[k]) / haute(NU[k]) < .62 and abs(large(A[k]) / large(NU[k]) - 1) < .16 for k in A), [haute(A[k]) / haute(NU[k]) for k in A])
ok("elle reste à plat dans son calque", max(b[4] for b in A.values()) < 1e-5)
A = boites(neuf(t_z=1200)); ok("Position Z : à 1200 pixels, deux fois plus petite, autour du milieu du texte", all(abs(haute(A[k]) / haute(NU[k]) - .5) < .01 for k in A) and abs(large(A[0]) / large(NU[0]) - .5) < .01 and mil(A[0]) > mil(NU[0]) + .3 and mil(A[5]) < mil(NU[5]) - .3)
A = boites(neuf(t_z=-600)); ok("négative : elle approche", all(1.9 < haute(A[k]) / haute(NU[k]) < 2.1 for k in A)); A = boites(neuf(t_z=-5000)); ok("passée derrière l'œil : une taille finie", max(haute(b) for b in A.values()) < 40)
for v in ({"t_rx": 0.0}, {"t_ry": 360.0}, {"t_z": 0.0}, {"t_flou": 0.0}, {"t_hasard": 0.0}): ok(f"{v} ne change rien", pareil(boites(neuf(**v)), NU))
o = neuf(t_ry=60); i = tr.animators(o)[0][0]; fx.set_param(o, i, SPEC["t_debut"], 50); A = boites(o); ok("la plage choisit les lettres qui basculent", all(abs(large(A[k]) - large(NU[k])) < .003 for k in (0, 1, 2)) and all(large(A[k]) < .7 * large(NU[k]) for k in (4, 5)))
o = neuf(t_ry=60); met(o, 2, {"t_ry": -60.0}); ok("deux animateurs opposés s'annulent", pareil(boites(o), NU, .01))
o = neuf("UN DEUX", t_ry=0); B = boites(o); i = met(o, 1, {"t_ry": 60.0}, by=1); A = boites(o); u = mil((A[0][0], A[1][1])) - mil((B[0][0], B[1][1])); ok("mot par mot : le mot tourne d'un bloc", abs(u) < .1 and A[1][1] - A[0][0] < .65 * (B[1][1] - B[0][0]), u)
o = neuf("H", t_rx=60); C.view_layer.update(); me = o.evaluated_get(C.evaluated_depsgraph_get()).to_mesh(); P = np.array([v.co[:2] for v in me.vertices]); m = (P[:, 1].min() + P[:, 1].max()) / 2; ok("Rotation X positive : le haut approche, comme un calque en 3D", np.ptp(P[P[:, 1] > m + .1, 0]) > 1.02 * np.ptp(P[P[:, 1] < m - .1, 0]))
o = neuf("H", t_ry=60); C.view_layer.update(); me = o.evaluated_get(C.evaluated_depsgraph_get()).to_mesh(); P = np.array([v.co[:2] for v in me.vertices]); m = (P[:, 0].min() + P[:, 0].max()) / 2; ok("Rotation Y positive : la droite approche", np.ptp(P[P[:, 0] > m, 1]) > 1.02 * np.ptp(P[P[:, 0] < m, 1]))
# mélangé aux autres réglages
o = neuf(t_ry=60, t_ech=50, t_rot=20, t_x=100, t_opacite=50); A = boites(o); ok("avec position, échelle, rotation, opacité", all(large(A[k]) < .6 * large(NU[k]) + .2 for k in A) and mil(A[2]) > mil(NU[2]) + .9)
o = neuf("AB\nCD", t_rx=30, t_flou=10, t_hasard=30); text_vertical.pose(o, True) if hasattr(text_vertical, "pose") else None; ok("deux lignes", len(boites(o)) >= 4)
o = neuf(t_ry=40); Y.dress(o, [1], color=(1, 0, 0), size=200); fx.rebuild(o); A = boites(o); ok("avec une lettre stylée", len(A) == 6 and haute(A[1]) > 1.8 * haute(A[0]), A)
# flou
o = neuf(t_flou=20); A = boites(o); ok("Flou : chaque lettre déborde de son bord", len(A) == 6 and all(large(A[k]) > large(NU[k]) + .2 for k in A), {k: large(A[k]) - large(NU[k]) for k in A}); ok("le module est au bout de la pile", o.modifiers[-1].name == lettres_flou.NOM)
i = tr.animators(o)[0][0]; fx.set_param(o, i, SPEC["t_debut"], 50); A = boites(o); ok("lettres hors de la plage : nettes", all(abs(large(A[k]) - large(NU[k])) < .003 for k in (0, 1, 2)) and large(A[5]) > large(NU[5]) + .2)
fx.add(C, o, "blur"); C.view_layer.update(); ok("un flou sur tout le calque passe avant", not lettres_flou.on(o) and lettres_flou.NOM not in o.modifiers); fx.save(o, [e for e in fx_pile.stack(o) if e[1] != "blur"]); ok("retiré, celui des lettres revient", lettres_flou.on(o) and lettres_flou.NOM in o.modifiers)
met(o, 1, {"t_y": 10.0}); ok("propriété retirée : plus rien à calculer", lettres_flou.NOM not in o.modifiers and len(boites(o)) == 6)
# hasard
o = neuf("MOTION EN 3D", t_hasard=100); B = boites(neuf("MOTION EN 3D", t_y=0)); o = neuf("MOTION EN 3D", t_hasard=100); A = boites(o, 1); ok("Au hasard : d'autres lettres, à la même place", A.keys() == B.keys() and all(abs(mil(A[k]) - mil(B[k])) < .12 for k in A) and sum(abs(large(A[k]) - large(B[k])) > .005 for k in A) > 5, {k: mil(A[k]) - mil(B[k]) for k in A})
ok("les espaces restent vides", len(A) == 10); ok("elles changent douze fois par seconde", pareil(A, boites(o, 2)) and not pareil(A, boites(o, 6)) and not pareil(A, boites(o, 11))); ok("la même image redonne les mêmes", pareil(A, boites(o, 1)))
i = tr.animators(o)[0][0]; fx.set_param(o, i, SPEC["t_hasard"], 50); A = boites(o, 1); n = sum(abs(large(A[k]) - large(B[k])) < .001 for k in A); ok("à 50 %, une partie des lettres est déjà bonne", 2 <= n <= 9, n)
o.data.body = "bonjour"; C.view_layer.update(); A = boites(o); m = next(m for m in o.modifiers if m.name.startswith(H.NOM)); ok("texte retapé : d'autres signes à tirer", len(A) == 7 and tr.inputs(m)["Nombre"].value == 26 and tr.inputs(m)["Tirage"].value.startswith("abc"), tr.inputs(m)["Tirage"].value)
ok("ce qui défile ressemble au texte", H.tirage("Nemo 24") == "abcdefghijklmnopqrstuvwxyz" and H.tirage("1 234") == "0123456789" and H.tirage("ВЕСНА") == "ВЕСНА" and H.tirage(" ") == "X", H.tirage("ВЕСНА"))
# le menu Propriété propose les nouvelles, un projet sans elles n'en porte rien
bpy.ops.nemo_kit.animator(do="PROP", i=i, key="t_flou"); ok("ajoutée depuis le panneau", "t_flou" in tr.used(o, i) and lettres_flou.on(o)); bpy.ops.nemo_kit.animator(do="UNPROP", i=i, key="t_flou"); ok("puis enlevée", not lettres_flou.on(o))
o = neuf(t_y=30, t_rot=10); ok("un animateur d'avant garde sa pile d'avant", not [m.name for m in o.modifiers if any(s in m.name for s in ("Milieu", "Bascule", "À plat", "flou", "Flou", "Hasard"))], [m.name for m in o.modifiers])
# le fond de texte et l'ombre restent dessous : leurs instances passent telles quelles
def poses(o): C.view_layer.update(); return sorted(round(i.matrix_world.translation.z, 4) for i in C.evaluated_depsgraph_get().object_instances if i.is_instance and i.parent and i.parent.original == o)
o = neuf(t_y=0); fx.add(C, o, "boite"); fx.add(C, o, "shadow"); a = poses(o); met(o, 1, {"t_flou": 20.0}); b = poses(o); ok("flou : le fond de texte et l'ombre restent dessous", a and set(b) <= set(a) and min(b) == min(a) and min(b) < .01, (a, b))
