"""Point d'ancrage animable : clés, expressions, parents, dossiers, effets, copies, rendu"""
import sys, os, math, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
import numpy as np
from mathutils import Matrix, Vector, Euler
from bl_ext.user_default.nemo_kit import anchor, ancre, dims, exprs, expr_commandes, graph, links, mouse, courbes, pivot, precomp, press, skin, tl_valeurs, trace, units, cadres, folders
ops, T = bpy.ops.nemo_kit, units.T()
P = anchor.PATH
def seul(*L):
    for x in bpy.context.scene.objects: x.select_set(x in L)
    bpy.context.view_layer.objects.active = L[0]
def faire(k, n=None):
    ops.add_layer("EXEC_DEFAULT", kind=k); o = bpy.context.object; o.name = n or k; return o
def maj(): bpy.context.view_layer.update()
def ecran(o):
    maj(); m = o.matrix_world.copy(); return np.array([list(m @ v)[:3] for v in cadres.box(o)]) * 100
def ecart(a, b): return float(np.abs(np.array(a) - np.array(b)).max())
def cle(o, f, v): S.frame_set(f); [setattr(o, n, x) for n, x in zip(("ak_ax", "ak_ay"), v)]
compo(1920, 1080); S = bpy.context.scene; S.tool_settings.use_keyframe_insert_auto = False
# sans chronomètre, rien de plus sur le calque
o = faire("RECT"); o.ak_ax += 20; ops.anchor("EXEC_DEFAULT", spot="TL")
ok("sans chronometre : ni contrainte, ni propriete", not len(o.constraints) and anchor.KEY not in o and not (o.animation_data and len(o.animation_data.drivers)))
ok("la ligne existe quand meme, en premier", tl_valeurs.base_props(o)[0] == P and [round(v) for _i, v in [(i, anchor.now(o)[i]) for i in (0, 1)]] == [0, 0], tl_valeurs.value_cells(o, P))
o.ak_montre = "\n".join(["location", P, "scale"]); ok("rangee avant Position", T.shown(o)[0] == P, T.shown(o))
# passer à l'ancrage animable ne bouge rien, et le retirer non plus
for k in ("RECT", "TEXT", "SOLID", "ELLIPSE"):
    o = faire(k, k + "a"); seul(o); o.ak_x, o.ak_y, o.ak_r, o.ak_scale_free = 700, 300, 30, True; o.ak_sx, o.ak_sy = 150, 60; e = faire("RECT", "enfant" + k); e.parent = o; e.location = (1, 1, 0)
    a, b = ecran(o), ecran(e); S.frame_set(1); mouse.stopwatch(bpy.context, o, P); c, d = ecran(o), ecran(e)
    ok(f"{k} : le chronometre ne bouge rien", ecart(a, c) < .02 and ecart(b, d) < .02 and len(T.curves_for(o, P)) == 3, (ecart(a, c), ecart(b, d)))
    cle(o, 20, (o.ak_ax + 80, o.ak_ay - 35)); T.key_if_animated(bpy.context, o, P, None)
    for f in (1, 7, 20, 30):
        S.frame_set(f); maj(); p = Vector(((T.curves_for(o, P)[0].evaluate(f) - o[anchor.HOME][0]) / 100, -(T.curves_for(o, P)[1].evaluate(f) - o[anchor.HOME][1]) / 100, 0))
        w = Matrix.LocRotScale(o.location, o.rotation_euler, o.scale); w.translation.z += o.delta_location.z; w = w @ Matrix.Translation(-p)
        if ecart(w, o.matrix_world) > 2e-4 or ecart(exprs.matrix(o, f).col[3][:2], o.matrix_world.col[3][:2]) > 2e-4 or (ancre.world(o) - o.matrix_basis.translation).length > 2e-4: ok(f"{k} image {f} : tourne et grandit autour de l'ancrage", False, (ecart(w, o.matrix_world), exprs.matrix(o, f), o.matrix_world))
    ok(f"{k} : autour de l'ancrage, a toutes les images", True)
    S.frame_set(20); a, b = ecran(o), ecran(e); mouse.stopwatch(bpy.context, o, P); ok(f"{k} : retirer les cles garde l'image et rend le calque simple", ecart(a, ecran(o)) < .02 and ecart(b, ecran(e)) < .02 and not anchor.on(o) and not len(o.constraints), (ecart(a, ecran(o)), ecart(b, ecran(e))))
# outil Y et grille : le calque ne bouge pas
o = faire("RECT", "Y"); seul(o)
for f, x in ((1, 200), (30, 1500)): S.frame_set(f); o.ak_x, o.ak_r = x, f; o.keyframe_insert("location", frame=f); o.keyframe_insert(units.ROT, frame=f)
S.frame_set(1); mouse.stopwatch(bpy.context, o, P); S.frame_set(12); A = ecran(o); ops.anchor("EXEC_DEFAULT", spot="BR"); anchor.keyed(bpy.context, o); S.frame_set(13); S.frame_set(12)
ok("ancrage anime, grille : image du moment intacte, une cle d'ancrage et une de position", ecart(A, ecran(o)) < .03 and pivot.nearest(o) == "BR" and [len(fc.keyframe_points) for p in (P, "location") for fc in T.curves_for(o, p)][:4] == [2, 2, 2, 3], (ecart(A, ecran(o)), pivot.nearest(o), [len(fc.keyframe_points) for p in (P, "location") for fc in T.curves_for(o, p)]))
# réinitialiser
dims.reset(o, P); ok("reinitialiser cette propriete", pivot.nearest(o) == "MC", o.ak_ax)
# expressions
CALQUE = "Solide"
r = faire("SOLID", "Solide"); w0, h0 = exprs.rect(r)[2:]
for t, x, y in (("[0, 0]", 0, 0), ("value + [100, -20]", w0 / 2 + 100, h0 / 2 - 20), ("s = sourceRectAtTime(); [s.left + s.width, s.top + s.height]", w0, h0), ("thisComp.layer('" + CALQUE + "').position", 960, 540)):
    e = expr_commandes.put(r, P, t); S.frame_set(5); S.frame_set(6); ok("expression " + t, not e and abs(r.ak_ax - x) < .1 and abs(r.ak_ay - y) < .1, (e, r.ak_ax, r.ak_ay))
expr_commandes.put(r, P, "[time*100, 0]"); q = faire("RECT", "Lecteur"); e = expr_commandes.put(q, "location", "L = thisComp.layer('" + CALQUE + "'); L.toComp(L.transform.anchorPoint)"); S.frame_set(26)
ok("lire anchorPoint dans une expression : toComp(anchorPoint) = la position", not e and abs(q.ak_x - r.ak_x) < .1 and abs(q.ak_y - r.ak_y) < .1, (e, q.ak_x, r.ak_x))
e = expr_commandes.put(q, "location", "thisComp.layer('" + CALQUE + "').transform.anchorPoint"); S.frame_set(26); ok("sa valeur est celle du panneau", not e and abs(q.ak_x - r.ak_ax) < .1 and abs(r.ak_ax - 104) < .1, (e, q.ak_x, r.ak_ax))
b = ecran(r); links.remove(r, P); ok("retirer l'expression rend un calque simple", not anchor.on(r) and not len(r.constraints), ecart(b, ecran(r)))
exprs.remove(q, "location"); e = expr_commandes.put(q, "location", "a = thisLayer.anchorPoint; [a[0] + 5, a[1]]"); S.frame_set(27); ok("sans chronometre, anchorPoint vaut 0, 0 comme avant", not e and abs(q.ak_x - 5) < .1, (e, q.ak_x)); exprs.remove(q, "location")
f_ = faire("RECT", "Gele"); expr_commandes.put(f_, P, "[time*50, time*20]"); n = expr_commandes.freeze(f_, P); S.frame_set(26); ok("convertir en images cles", n > 20 and len(T.curves_for(f_, P)) == 3 and abs(f_.ak_ax - f_[anchor.HOME][0] - 52) < .1, (n, f_.ak_ax))
q2 = faire("RECT", "Fouet"); err = links.put(q2, P, None, "valeur", f_, P); S.frame_set(25); S.frame_set(26); ok("pickwhip d'ancrage a ancrage", not err and abs(q2.ak_ax - f_.ak_ax) < .1 and abs(q2.ak_ay - f_.ak_ay) < .1, (err, q2.ak_ax, f_.ak_ax)); links.remove(q2, P)
# clés : copier, coller, dupliquer, reparenter
a = faire("RECT", "Source"); seul(a); S.frame_set(1); mouse.stopwatch(bpy.context, a, P); cle(a, 11, (0, 0)); T.key_if_animated(bpy.context, a, P, None)
for x in S.objects:
    for fc in T.curves_of(x):
        for k in fc.keyframe_points: k.select_control_point = False
for fc in T.curves_of(a):
    for k in fc.keyframe_points: k.select_control_point = True
S.frame_set(5); c = faire("RECT", "Cible"); seul(a); ops.press("EXEC_DEFAULT", do="COPY"); seul(c); ops.press("EXEC_DEFAULT", do="PASTE")
F = T.curves_for(c, P); ok("cles d'ancrage collees sur un calque qui n'en avait pas", len(F) >= 2 and [round(k.co.x) for k in F[0].keyframe_points] == [5, 15], [len(F)] + ([round(k.co.x) for k in F[0].keyframe_points] if F else []))
seul(a); ops.duplicate("EXEC_DEFAULT"); d = bpy.context.object; S.frame_set(6); ok("dupliquer : la copie a son propre mecanisme", d != a and anchor.on(d) and all(v.targets[0].id == d for q in d.animation_data.drivers if "Ancrage" in q.data_path for v in q.driver.variables) and ecart(ecran(a)[:, :2], ecran(d)[:, :2]) < .02)
p = faire("ELLIPSE", "Parent"); p.ak_r, p.ak_x = 25, 400; maj(); w = ecran(a); T.attach(a, p); ok("devenir enfant sans bouger", ecart(w, ecran(a)) < .03, ecart(w, ecran(a))); T.attach(a, None); ok("quitter son parent sans bouger", ecart(w, ecran(a)) < .03, ecart(w, ecran(a)))
# dossier animé par son ancrage
c1, c2 = faire("RECT", "D1"), faire("ELLIPSE", "D2"); c2.ak_x = 1300; seul(c1, c2); ops.folder("EXEC_DEFAULT", do="NEW"); k = next(x for x in S.objects if "ak_ctl" in x); seul(k); S.frame_set(1); w = ecran(c2); mouse.stopwatch(bpy.context, k, P); ok("dossier : rien ne bouge", ecart(w, ecran(c2)) < .02)
cle(k, 20, (k.ak_ax + 100, k.ak_ay)); T.key_if_animated(bpy.context, k, P, None); ok("dossier : son contenu suit l'ancrage", abs((ecran(c2) - w)[0][0] + 100) < .05, (ecran(c2) - w)[0]); w = ecran(c2); precomp.attach(c2, None); ok("sortir du dossier sans bouger", ecart(w, ecran(c2)) < .03, ecart(w, ecran(c2)))
# 3D
z = faire("RECT", "Z"); z["ak_3d"] = True; z.rotation_euler = (.3, .5, .1); maj(); w = ecran(z); z.ak_az = 200; ok("Z : le calque recule le long de son axe", abs(np.linalg.norm((ecran(z) - w)[0]) - 200) < .05 and abs((ancre.world(z) - z.matrix_basis.translation).length) < 1e-3, z.ak_az)
seul(z); w = ecran(z); ops.anchor("EXEC_DEFAULT", spot="TL"); ok("grille en 3D : ne bouge pas", ecart(w, ecran(z)) < .05, ecart(w, ecran(z)))
# éditeur de graphes
seul(a); L = [l.name for l in graph.lines(bpy.context)]; ok("graphe : X et Y de l'ancrage", len([n for n in L if "ancrage" in n.lower() or "anchor" in n.lower() or "锚点" in n]) == 2, L)
# rendu : la même image qu'un calque dont on a calculé la position à la main
for x in [x for x in bpy.data.objects if x.type != 'CAMERA']: bpy.data.objects.remove(x)
S.render.resolution_x, S.render.resolution_y = 480, 270
def image(n, f):
    rendu(n, f); i = bpy.data.images.load(S.render.filepath, check_existing=False); v = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(v); return v
o = faire("RECT", "Rendu"); o.scale = (.35, .2, 1); ops.fx_add("EXEC_DEFAULT", kind="shadow") if hasattr(ops, "fx_add") else None
for f, r_ in ((1, 0), (20, 90)): S.frame_set(f); o.ak_r = r_; o.keyframe_insert(units.ROT, frame=f)
S.frame_set(1); mouse.stopwatch(bpy.context, o, P); cle(o, 20, (o.ak_ax + 150, o.ak_ay + 60)); T.key_if_animated(bpy.context, o, P, None); o.ak_flou = True
lot = lambda n: [image(f"{n}{f}{b}", f) for b in (0, 1) if setattr(S.render, "use_motion_blur", bool(b)) is None for f in (1, 9, 15)]
V = lot("a")
M = {}
for f in range(-1, 24): S.frame_set(f); M[f] = o.matrix_world.translation.copy()
anchor.forget(o); courbes._drop(o, P)
for f, m in M.items():
    for i in range(2): o.location[i] = m[i]
    o.keyframe_insert("location", frame=f)
for fc in T.curves_for(o, "location"):
    for q in fc.keyframe_points: q.interpolation = "LINEAR"
B = lot("b")
D = [float(np.abs(x - y).max() * 255) for x, y in zip(V, B)]; ok("rendu et ombre : comme la position calculee a la main", max(D[:3]) < 3 and V[1].std() > .01, D); ok("rendu avec flou de mouvement", float(np.abs(V[4] - B[4]).mean() * 255) < .5 and np.abs(V[4] - V[1]).max() > .1, (D, float(np.abs(V[4] - B[4]).mean() * 255)))
print("FIN")
