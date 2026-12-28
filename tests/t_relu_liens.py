"""Défauts trouvés en relisant la 0.8.5, partie 4 : liens entre propriétés, expressions, scripts, parents et nuls d'un tracé"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import random, tempfile
from mathutils import Vector
from bl_ext.user_default.nemo_kit import anchor, ancre, attache, dossier, expr_commandes as EC, expr_notes, expr_saisie, exprs, liens_lus, links, nul_suit, nuls_points as N, pen, pen_points as pp, rig_volet, scripts, trace, units
T = units.T(); A = bpy.ops.nemo_kit; D = bpy.data; C = bpy.context
def calque(kind, nom, **k): A.add_layer(kind=kind, **k); o = C.object; o.name = nom; C.view_layer.update(); return o
def seul(*L): T.pick(C, list(L)); C.view_layer.update()
def a_l_image(f): sc.frame_set(f); C.view_layer.update()
def pilotes(o): return sorted((d.data_path, d.array_index) for d in o.animation_data.drivers) if o.animation_data else []
def script(code):
    p = os.path.join(tempfile.mkdtemp(), "essai.jsx"); open(p, "w", encoding="utf-8").write(code); return scripts.launch(p, code=code)
def dit(o, t):
    err = EC.put(o, "location", t); return err or [round(v, 2) for v in exprs.out(o, "location", exprs.post(o, "location", sc.frame_current))]
def pres(a, b, t=1e-4): return all(abs(x - y) < t for x, y in zip(a, b))
def trajet(o, F): 
    out = []
    for f in F: a_l_image(f); out += [tuple(o.matrix_world @ Vector((x, y, 0)))[:2] for x, y in ((0, 0), (1, 0), (0, 1))]
    return out

# ---- 1. un lien par axe, et un tremblement par-dessus
compo(); a, b, c = (calque("SOLID", n) for n in ("A", "B", "C")); b.location, c.location = (1, 0, 0), (0, 2, 0)
links.put(a, "location", 0, "valeur", b, "location", 0); links.put(a, "location", 1, "valeur", c, "location", 1); C.view_layer.update()
ok("relier Y à un autre calque garde le lien de X", pilotes(a) == [("location", 0), ("location", 1)] and pres(a.matrix_world.translation, (1, 2)), (pilotes(a), a.matrix_world.translation[:]))
ok("la ligne nomme les deux calques, la saisie aussi", "B" in links.shown(a, "location") and "C" in links.shown(a, "location") and expr_saisie.source(a, "location") == '[thisComp.layer("B").transform.position[0], thisComp.layer("C").transform.position[1]]', expr_saisie.source(a, "location"))
links.put(a, "location", 0, "valeur", c, "location", 1); ok("relier X de nouveau remplace le sien seulement", pilotes(a) == [("location", 0), ("location", 1)] and len(liens_lus.notes(a)["location"]["autres"]) == 1, liens_lus.notes(a))
EC.put(b, "scale", "[50, 50]"); links.put(c, "scale", None, "valeur", b, "scale"); seul(b, c); random.seed(7); A.expression("EXEC_DEFAULT", kind="WIGGLE", path="scale", freq=2, amp=30); S = []      # un tirage fixe : au hasard, deux images sur trois avaient parfois la même valeur
for f in (0, 5, 9): a_l_image(f); S.append([round(o.matrix_world.to_scale()[0], 3) for o in (b, c)])
ok("wiggle choisi au menu remplace l'expression ou le lien", expr_notes.rec(b, "scale") is None and all(len({s[i] for s in S}) == 3 for i in (0, 1)), S)
EC.put(b, "location", "[10, 10]"); seul(b); r = A.expression("EXEC_DEFAULT", kind="CYCLE", path="location"); ok("loopOut refusé faute de clés laisse l'expression en place", r == {"CANCELLED"} and expr_notes.on(b, "location"))

# ---- 2. l'écriture des expressions
compo(); o = calque("SOLID", "J")
for t, v in (("function f(x){return-x}; f([3,4])", [-3, -4]), ("function f(x){return[1,2]+x}; f([3,4])", [4, 6]), ("var a=[1,2,3],i=0; a[i++]+=10; [a[0], a[1]*100+i]", [11, 201]), ("function position(t){return [t,t]}; position(7)", [7, 7]),
             ("“l’été”.length+[0,0]", [5, 0]), ("‘abc’.length+[0,0]", [3, 0]), ('"l’été “x”".length+[0,0]', [9, 0]), ("hslToRgb([-0.25,1,.5,1])*100", [50, 0])):
    r = dit(o, t); ok("expression : " + t, not isinstance(r, str) and r[:2] == v, r)
x = calque("TEXT", "Texte"); a_l_image(12)
for t, v in (("timeToTimecode(1,30)", "00:00:01:00"), ("timeToTimecode(time)", "00:00:00:12"), ('"l’été"', "l’été")): EC.put(x, expr_notes.TEXT, t); ok("texte : " + t, x.data.body == v, x.data.body)

# ---- 3. les scripts, dans une compo fermée
compo(); r = script("""var a = app.project.activeItem, c = app.project.items.addComp("Autre", 300, 200, 1, 2, 29.97), l = c.layers.addSolid([1, 0, 0], "rouge", 50, 50, 1); l.property("Position").setValue([33, 44]);
c.layers.addNull(); $.writeln(Math.round(c.frameRate * 100) / 100); $.writeln(l.duplicate().name + " " + c.numLayers + " " + a.numLayers); var p = c.layers.precompose([1, 2], "Pre"); p.name = "Neuf"; $.writeln(c.name + " " + p.name + " " + p.numLayers);
var t = c.layers.addText("abc"), d = t.sourceText.value; d.fontSize = 77; d.fillColor = [1, 0, 0]; t.sourceText.setValue(d); var u = c.layers.addText("xyz"); u.sourceText.setValue(t.sourceText.value); $.writeln(Math.round(u.sourceText.value.fontSize) + " " + u.sourceText.value.fillColor);""")
ok("compo à 29,97, copie et précomposition au bon endroit, style copié", not r.err and [str(q).strip() for q in r.log] == ["29.97", "rouge.001 3 0", "Autre Neuf 2", "77 1,0,0"], (r.err, r.log))
q = D.scenes["Autre"].objects["rouge"]; ok("position écrite d'après la taille de sa compo", pres(q.location, (.33 - 1.5, 1 - .44)), q.location[:])
o = calque("SOLID", "Lit"); ok("comp(…) lit la compo nommée", dit(o, 'var c=comp("Autre"), n=0; for(var i=1;i<=c.numLayers;i++) if(c.layer(i).name=="rouge") n=c.layer(i).index*100+i; [n,0]')[0] % 101 == 0 and dit(o, '[comp("Autre").numLayers, thisComp.numLayers]')[:2] == [6, 1], (dit(o, 'comp("Autre").layer(1).position'), dit(o, '[comp("Autre").numLayers, thisComp.numLayers]')))
EC.put(o, "location", 'comp("Autre").layer("rouge").position'); script('var c = app.project.activeItem; c.layer("Lit").name = "Lecteur";'); e = calque("SOLID", "Suiveur"); EC.put(e, "location", 'thisComp.layer("Lecteur").position'); script('app.project.activeItem.layer("Lecteur").name = "Autre nom";')
ok("renommer par script fait suivre les expressions", 'layer("Autre nom")' in expr_notes.rec(e, "location")["t"], expr_notes.rec(e, "location"))

# ---- 4. quitter un parent tourné, avec des clés
F = range(1, 40, 3)
for nom, axes, trou in (("toutes les clés", (0, 1, 2), False), ("X seul", (0,), False), ("des clés différentes", (0, 1), True)):
    compo(); n = calque("NULL", "N"); n.location, n.rotation_euler.z, n.scale = (1, 1, 0), .7, (2, 2, 2); o = calque("SOLID", "E"); o.parent = n
    for f, p in ((1, (0, 0, 0)), (20, (1, .5, 0)), (35, (-1, 2, 0))):
        o.location = p
        for i in axes:
            if not (trou and i == 1 and f == 20): o.keyframe_insert("location", index=i, frame=f)
    avant = trajet(o, F); a_l_image(1); attache.attach(o, None); apres = trajet(o, F); ok(f"retirer un parent tourné garde le trajet : {nom}", o.parent is None and max(abs(x - y) for p, q in zip(avant, apres) for x, y in zip(p, q)) < 2e-3)
compo(); n = calque("NULL", "N"); n.location = (1, 1, 0); o = calque("SOLID", "E")
for f, p in ((1, (0, 0, 0)), (20, (1, 0, 0))): o.location = p; o.keyframe_insert("location", frame=f)
a_l_image(1); script('var c = app.project.activeItem; c.layer("E").parent = c.layer("N");'); n.location.x = 2; avant = trajet(o, F); a_l_image(1); script('app.project.activeItem.layer("E").parent = null;'); ok("un script retire le parent sans faire sauter le calque", o.parent is None and max(abs(x - y) for p, q in zip(avant, trajet(o, F)) for x, y in zip(p, q)) < 1e-4)

# ---- 5. la physique et le texte décomposé
compo(); sc.frame_end = 49; o = calque("SOLID", "Balle"); o.scale = (.1, .1, 1); anchor.ensure(o); v = list(o[ancre.KEY]); o[ancre.KEY] = [v[0] + 400, v[1], 0]; o.update_tag(); a_l_image(0); la = o.matrix_world.translation.copy()
seul(o); A.physics(); a_l_image(0); ok("simuler un calque à l'ancre déplacée : il ne saute pas", (o.matrix_world.translation - la).length < .02, (la[:], o.matrix_world.translation[:]))
compo(); m = calque("NULL", "Meneur")
for f, x in ((1, 0), (20, 2)): m.location = (x, 0, 0); m.keyframe_insert("location", frame=f)
p = calque("SOLID", "Lié"); links.put(p, "location", None, "valeur", m, "location"); seul(p); ok("un calque relié par une flèche ne se simule pas", A.physics() == {"CANCELLED"} and not T.curves_for(p, "location"))
t = calque("TEXT", "Txt"); t.data.body = "un deux"; links.put(t, "location", None, "valeur", m, "location"); a_l_image(1); seul(t); A.explode_text(by="WORD", folder=False); L = list(C.selected_objects); a = [q.matrix_world.translation.x for q in L]; a_l_image(20); b = [q.matrix_world.translation.x for q in L]
ok("un texte relié se décompose en morceaux qui suivent", len(L) == 2 and all(abs(y - x - 2) < 1e-4 for x, y in zip(a, b)), (a, b))

# ---- 6. alléger une partie des clés, retourner des paliers
compo(); o = calque("SOLID", "CL"); seul(o); fc = lambda: next(k for k in T.curves_for(o, "location") if k.array_index == 0)
for f, x in [(1, 0), (20, 3)] + [(20 + k, 3 + .3 * k) for k in range(1, 16)] + [(60, 0)]: o.location = (x, 0, 0); o.keyframe_insert("location", index=0, frame=f)
for k in fc().keyframe_points:
    k.select_control_point = 20 <= k.co.x <= 35
    if k.co.x in (1, 20): k.handle_left_type = k.handle_right_type = "FREE"; k.handle_right = (k.co.x + 8, k.co.y); k.handle_left = (k.co.x - 8, k.co.y)
    if k.co.x >= 35: k.interpolation = "LINEAR"
fc().update(); X = (4, 8, 12, 16, 25, 30, 42, 48); avant = [fc().evaluate(x) for x in X]; n = len(fc().keyframe_points); A.spring(do="CLEAN")
ok("alléger des clés choisies ne change rien autour", len(fc().keyframe_points) < n and pres(avant, [fc().evaluate(x) for x in X], .02), (avant, [fc().evaluate(x) for x in X]))
compo(); o = calque("SOLID", "RV"); seul(o)
for f, x in ((1, 0), (11, 1), (21, 5)): o.location = (x, 0, 0); o.keyframe_insert("location", index=0, frame=f)
for k, i in zip(fc().keyframe_points, ("CONSTANT", "LINEAR", "LINEAR")): k.interpolation, k.select_control_point = i, True
A.keys_time(mode="REVERSE"); ok("ordre inversé : le palier suit son tronçon", [k.interpolation for k in fc().keyframe_points][:2] == ["LINEAR", "CONSTANT"], [k.interpolation for k in fc().keyframe_points])

# ---- 7. les nuls d'un tracé
def place(o, k): s, i = N.spots(o)[k]; return (o.matrix_world @ o.data.splines[s].bezier_points[i].co).xy
def ou(e): return e.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.xy
compo(); o = calque("RECT", "Forme"); o.scale = (.5, .5, 1); C.view_layer.update(); tire = N.drive(C, o, [2])[0]; suit = N.follow(C, o, [3])[0]; C.view_layer.update(); la = place(o, 2).copy(); ici = place(o, 3).copy()
P = pp.read(o.data); garde = pp.copy(P); pp.insert(P[0], 0, .5); pp.write(o.data, P); C.view_layer.update()
ok("un point ajouté : chaque nul garde le sien", N.held(o) == {3} and list(suit[nul_suit.WHICH]) == [0, 4] and (ou(suit) - ici).length < 1e-4 and (place(o, 3) - la).length < 1e-4, (N.held(o), list(suit[nul_suit.WHICH])))
tire.location.x += .5; C.view_layer.update(); V = [v.co.xy.copy() for v in o.evaluated_get(C.evaluated_depsgraph_get()).to_mesh().vertices]; ok("le nul tire le bon coin", max((o.matrix_world @ v.to_3d()).x for v in V) > la.x + .4); tire.location.x -= .5
pp.write(o.data, garde); ok("geste annulé : les numéros reviennent", N.held(o) == {2} and list(suit[nul_suit.WHICH]) == [0, 3], (N.held(o), list(suit[nul_suit.WHICH])))
P = pp.read(o.data); pen.remove_point(P, 0, 0); pp.write(o.data, P); ok("un point enlevé : pareil", N.held(o) == {1} and list(suit[nul_suit.WHICH]) == [0, 2])
P = pp.read(o.data); pp.flip(P[0]); pp.write(o.data, P); C.view_layer.update(); ok("tracé retourné : pareil", (place(o, next(iter(N.held(o)))) - la).length < 1e-4 and (ou(suit) - ici).length < 1e-4)
compo(); o = calque("RECT", "Forme"); o.scale = (.5, .5, 1); seul(o); A.folder(do="NEW"); e = N.follow(C, o, [1])[0]; C.view_layer.update(); from bl_ext.user_default.nemo_kit import precomp; precomp.settle(sc); C.view_layer.update(); k = e.parent
vrai = dossier.is_ctl(k); k.location.x += 1; k.rotation_euler.z = .4; C.view_layer.update(); ok("un nul rangé avec sa forme ne bouge qu'une fois avec le dossier", vrai and (ou(e) - place(o, 1)).length < 1e-4 and (exprs.matrix(e, 1).translation.xy - place(o, 1)).length < 1e-4, (vrai, ou(e)[:], place(o, 1)[:], exprs.matrix(e, 1).translation[:]))
e.location.x = .3; C.view_layer.update(); la = ou(e).copy(); attache.attach(e, None); C.view_layer.update(); nul_suit.wire(e); C.view_layer.update(); ok("sorti du dossier, il reste en place", (ou(e) - la).length < 1e-4, (la[:], ou(e)[:]))

# ---- 8. points ajoutés à un tracé animé à contour progressif, flèches du clavier
compo(); o = calque("RECT", "Plume"); P = pp.read(o.data); P[0]["plume"] = [20.0, 5.0, 0.0, 0.0]; pp.write(o.data, P); trace.key(o, 1); trace.key(o, 20); rig_volet.subdivide(o); L = [[len(p) for p in s[1:]] for sh in pp.poses(o).values() for s in sh]
ok("ajouter des points garde le contour progressif de chaque clé", all(len(q) == 8 and 8 in q for q in L), L)
compo(); p = calque("SOLID", "P"); q = calque("SOLID", "Q"); q.parent = p; seul(p, q)
from bl_ext.user_default.nemo_kit import commands; vue = commands.comp_view; commands.comp_view = lambda _c: True; a = q.matrix_world.translation.x; A.nudge(x=10); commands.comp_view = vue; C.view_layer.update(); ok("les flèches ne poussent qu'une fois un enfant choisi avec son parent", abs(q.matrix_world.translation.x - a - .1) < 1e-5, q.matrix_world.translation.x - a)
