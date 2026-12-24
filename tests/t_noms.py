"""Renommer et sélectionner par lot ; régler, dupliquer et rogner des compos"""
import sys, os, bpy, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, names as N, comps as C, exprs, expr_commandes, folders, dossiers_lus, layers, aplats, comp, precomp
S = bpy.context.scene; O = bpy.ops.nemo_kit; W = bpy.context.window_manager
def neuf(k="RECT", x=0, y=0, e=.1, c=(1, 1, 1), n=None):
    O.add_layer("EXEC_DEFAULT", kind=k, color=c); o = bpy.context.object; o.scale = (e, e, 1); o.location = (x, y, 0); o.name = n or o.name; bpy.context.view_layer.update(); return o
def choisir(*L):
    for o in S.objects: o.select_set(o in L)
    if L: bpy.context.view_layer.objects.active = L[0]
T = units.T()
def barre(o, a, b): o.ak_duree = True; T.set_span(o, a, b)
compo(800, 600); a, b, c = neuf(n="Carte rouge", c=(1, 0, 0)), neuf(n="carte verte", c=(0, 1, 0)), neuf("ELLIPSE", n="Bille", c=(1, 0, 0)); b.location.x = 1
expr_commandes.put(c, "location", 'thisComp.layer("Carte rouge").transform.position + [10, 0]'); S.frame_set(1); ok("expression de départ", exprs.on(c, "location") and abs(exprs.matrix(c, 1).translation.x - .1) < .002, exprs.matrix(c, 1).translation[:])
q = S.ak_names; q.where = "ALL"; q.find, q.to = "carte", "Fiche"; ok("aperçu", [n for _x, n in N.plan(bpy.context, q)] == ["Fiche verte", "Fiche rouge"], N.plan(bpy.context, q)); O.names()
ok("chercher et remplacer, sans casse", {a.name, b.name, c.name} == {"Fiche rouge", "Fiche verte", "Bille"}, (a.name, b.name)); ok("l'expression suit le nouveau nom", '"Fiche rouge"' in exprs.recs(c)["location"]["t"] and exprs.on(c, "location"), exprs.recs(c)["location"])
q.base, q.first = "P ##", 9; O.names(); ok("numéroter sur deux chiffres, dans l'ordre de la timeline", [o.name for o in dossiers_lus.ordered(S) if o.type != "CAMERA"] == ["P 09", "P 10", "P 11"], [o.name for o in dossiers_lus.ordered(S)])
N.rename([(a, "P 10"), (b, "P 11")]); ok("noms échangés sans collision", (a.name, b.name) == ("P 10", "P 11") and '"P 10"' in exprs.recs(c)["location"]["t"], (a.name, b.name, exprs.recs(c)["location"]["t"]))
choisir(a); O.pick(by="COLOR"); ok("même couleur", set(bpy.context.selected_objects) == {a, c}); choisir(a); O.pick(by="SORT"); ok("même sorte", set(bpy.context.selected_objects) == {a, b, c} - ({c} if N.sort_of(c) != "SHAPE" else set())); choisir(a); O.pick(by="INVERT"); ok("inverser", set(bpy.context.selected_objects) == {b, c})
choisir(a, b); O.folder("EXEC_DEFAULT", do="NEW"); q.where, q.before = "ALL", "X "; O.names(); ok("les dossiers aussi", any(k.name.startswith("X ") for k in S.collection.children), [k.name for k in S.collection.children])
# compos
compo(800, 600); S.frame_end = 99; o = neuf(x=2, y=1, e=.25); o.keyframe_insert("location", frame=0); o.location.x = -2; o.keyframe_insert("location", frame=50); barre(o, 0, 49); expr_commandes.put(neuf("ELLIPSE", n="Suit"), "location", f'thisComp.layer("{o.name}").transform.position')
O.comps(do="COPY"); D = bpy.context.window.scene; d = next(x for x in D.objects if x.name.startswith("Rectangle")); e = next(x for x in D.objects if x.name.startswith("Suit")); ok("copie de compo : tout est à elle", D != S and D.name == f"{S.name} 2" and d != o and d.data != o.data and d.animation_data.action != o.animation_data.action and aplats.color_source(d) != aplats.color_source(o), (D.name, S.name, d.name, d.data != o.data, d.animation_data.action.name, o.animation_data.action.name, aplats.color_source(d) != aplats.color_source(o)))
ok("copie : l'expression vise le calque de la copie", f'"{d.name}"' in exprs.recs(e)["location"]["t"] and exprs.on(e, "location"), exprs.recs(e)["location"]["t"])
k = W.ak_comps; S.ak_pris = D.ak_pris = True; k.use_fps, k.fps = True, 50; k.use_size, k.size, k.fit = True, "1080x1920", "FILL"; k.use_color, k.color = True, (0, 0, 1); f0 = S.render.fps; O.comps(do="SET")
K = [round(p.co.x) for p in T.curves_for(o, "location")[0].keyframe_points]; r = 50 / f0; ok("cadence : clés, barre et durée au même temps", K == [0, round(50 * r)] and round(o.ak_sortie) == round(50 * r) - 1 and S.frame_end == round(100 * r) - 1, (f0, K, o.ak_sortie, S.frame_end))
z = 1920 / 600; ok("taille : les deux compos, contenu agrandi, caméra au format", all((s.render.resolution_x, s.render.resolution_y) == (1080, 1920) and abs(s.camera.data.ortho_scale - 19.2) < .001 for s in (S, D)) and abs(o.scale.x - .25 * z) < 1e-3 and abs(T.curves_for(o, "location")[0].keyframe_points[0].co.y - 2 * z) < 1e-3, (o.scale.x, z))
ok("fond : chacune le sien", S.world != D.world and comp.get_background(S) == (0, 0, 1) == comp.get_background(D))
bpy.context.window.scene = S; compo(800, 600); S.frame_end = 99; o = neuf(x=1, y=.5, e=.25); barre(o, 20, 59); o.keyframe_insert("scale", frame=30); v = neuf("ELLIPSE", x=2, y=.5, e=.1); barre(v, 30, 69)
O.comps(do="CROP"); bpy.context.view_layer.update(); ok("rogner sur le contenu : 170 × 100", (S.render.resolution_x, S.render.resolution_y) == (170, 100) and abs(o.location.x + .35) < .002, (S.render.resolution_x, S.render.resolution_y, o.location[:2])); p = rendu("crop", 40); ok("rogné : bord à bord au rendu", p(2, 50)[0] > 200 and p(167, 50)[0] > 200 and p(120, 90)[0] < 30, (p(2, 50), p(167, 50), p(120, 90)))
O.comps(do="TIME"); ok("rogner la durée : 50 images à partir de 0", S.frame_end == 49 and round(o.ak_entree) == 0 and round(T.curves_for(o, "scale")[0].keyframe_points[0].co.x) == 10, (S.frame_end, o.ak_entree))
print("FIN")
