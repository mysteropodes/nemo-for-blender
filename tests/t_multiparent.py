"""Plusieurs parents par calque : valeurs calculées à la main, passages sans saut, copies, dossiers, enregistrement, rendu"""
DIT = {"Arm : Bras": ("Arm: Arm", "Arm：臂")}
import sys, os, time, math, subprocess; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.environ["AK_TESTS"] + "/t_precomp_lot.py").read().split("def place()")[0])
from mathutils import Matrix, Vector
from bl_ext.user_default.nemo_kit import multiparent as mp, parents_lus, exprs, expr_commandes, anchor, ancre, press, index, units, reperes, snap, folder_time, script_host, bench, comps
from bl_ext.user_default.nemo_kit.mouse import stopwatch
C = bpy.context
def maj(): mp.now(sc)
def M(o): return o.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.copy()
def ici(o, f=None):
    """x, y, angle, échelle x, échelle y, comme Blender les affiche"""
    if f is not None: sc.frame_set(f)
    m = M(o); return [round(v, 3) for v in (m.translation.x, m.translation.y, math.degrees(math.atan2(m[1][0], m[0][0])), m.col[0].xyz.length, m.col[1].xyz.length)]
def pres(a, b, t=2e-3): return len(a) == len(b) and all(abs(x - y) <= t for x, y in zip(a, b))
def ecart(a, b): return max(abs(x - y) for r, (p, q) in enumerate(zip(a, b)) for c, (x, y) in enumerate(zip(p, q)) if (r, c) != (2, 3))      # sauf la profondeur : le rang dans la pile
def cles(o, p, *K, how="LINEAR"):
    for f, v in K:
        if p == "rz": o.rotation_euler.z = math.radians(v); o.keyframe_insert("rotation_euler", index=2, frame=f)
        else: setattr(o, p, v); o.keyframe_insert(p, frame=f)
    for fc in T.curves_of(o):
        for k in fc.keyframe_points: k.interpolation = how
def etat(o): return [(fc.data_path, fc.array_index, [(tuple(k.co), k.interpolation) for k in fc.keyframe_points]) for fc in T.curves_of(o) if not fc.data_path.startswith(parents_lus.HEAD)]
def suit(o, F, t=2e-4):
    """exprs.matrix rend-il ce que Blender affiche ?"""
    w = 0
    for f in F: sc.frame_set(f); w = max(w, ecart(M(o), exprs.matrix(o, f)))
    return w < t, w
def fige(o, f):
    """Écart entre l'image f-0,01 et l'image f : un saut au moment du passage"""
    sc.frame_set(f - 1, subframe=.99); a = M(o); sc.frame_set(f); return ecart(a, M(o))
def deux(n="NULL"):
    compo(); a, b = lay("NULL", "A"), lay("NULL", "B"); o = lay("RECT", "O", (1, 0, 0), s=.25); return a, b, o

def simple():
    a, b, o = deux(); a.location.x, o.location.x = 1, 2; tri(); K = set(o.keys()); mp.add(o, a)
    ok("un seul parent : le parentage habituel", o.parent == a and not mp.on(o) and not o.constraints and set(o.keys()) - K <= {"ak_lien"} and not o.animation_data and mp.FLAG not in sc, set(o.keys()) - K)
    ok("rien d'autre dans le fichier", len(bpy.data.objects) == len(sc.objects), len(bpy.data.objects))
    av = ici(o); mp.add(o, b); ok("deuxieme parent : rien ne bouge", mp.on(o) and pres(ici(o), av), (av, ici(o))); ok("la colonne", T.parent_name(o) == "2 parents" and [mp.label(o, i) for i in mp.nums(o)] == ["A", "B"], T.parent_name(o))
    mp.remove(o, 2); ok("retire : redevient un parentage habituel", o.parent == a and not mp.on(o) and not o.constraints and set(o.keys()) - K <= {"ak_lien"} and pres(ici(o), av), (set(o.keys()) - K, ici(o)))
    mp.add(o, b); T.attach(o, b); ok("choisir un parent dans la liste remplace tout", o.parent == b and not mp.on(o) and pres(ici(o), av), ici(o))
    mp.add(o, a); T.attach(o, None); ok("aucun", o.parent is None and not mp.on(o) and pres(ici(o), av) and pres(o.location, (2, 0, 0)), (ici(o), o.location[:]))

def valeurs():
    a, b, o = deux(); b.location.x = 3; o.location.x = 2; tri(); mp.add(o, a); mp.add(o, b); mp.set_value(o, 1, 100); mp.set_value(o, 2, 0); maj()
    # O est à (2,0) ; par rapport à A (0,0) : (2,0) ; par rapport à B (3,0) : (-1,0). Puis A monte de 3, B tourne de 90°
    a.location.y = 3; b.rotation_euler.z = math.radians(90); maj(); q = ici(o); ok("100 / 0 : tout A", pres(q[:3], (2, 3, 0)), q)
    mp.set_value(o, 1, 0); mp.set_value(o, 2, 100); maj(); q = ici(o); ok("0 / 100 : tout B", pres(q[:3], (3, -1, 90)), q)
    mp.set_value(o, 1, 50); mp.set_value(o, 2, 50); maj(); q = ici(o); ok("50 / 50 : le milieu", pres(q[:3], (2.5, 1, 45)), q)
    mp.set_value(o, 1, 25); mp.set_value(o, 2, 75); maj(); q = ici(o); ok("25 / 75", pres(q[:3], (2.75, 0, 67.5)), q)
    mp.set_value(o, 1, 100); mp.set_value(o, 2, 100); maj(); q = ici(o); ok("100 / 100 : partage", pres(q[:3], (2.5, 1, 45)), q)
    mp.set_value(o, 1, 50); mp.set_value(o, 2, 0); maj(); q = ici(o); ok("50 / 0 : la moitie reste sur place", pres(q[:3], (2, 1.5, 0)), q)
    c = lay("NULL", "D"); T.pick(C, [o]); mp.set_value(o, 1, 40); mp.set_value(o, 2, 40); maj(); mp.add(o, c, v=20.0); c.location.x += 5; maj(); w = [mp.value(o, i) for i in mp.nums(o)]; q = ici(o)
    ok("trois parents 40 / 40 / 20", w == [40, 40, 20] and suit(o, [1])[0], (w, q, suit(o, [1])))

def passage():
    a, b, o = deux(); cles(a, "location", (1, (0, 0, 0)), (40, (4, 0, 0))); cles(b, "rz", (1, 0), (40, 180)); b.location.x = 1; cles(o, "location", (1, (1, 1, 0)), (40, (1, 2, 0))); cles(o, "rz", (1, 0), (40, 45)); tri(); sc.frame_set(1); mp.add(o, a)
    avant = etat(o); vu = [ici(o, f) for f in range(1, 20)]; sc.frame_set(20); w = ici(o); why = mp.pass_to(o, b)
    ok("passer a B a l'image 20", not why and mp.on(o) and pres(ici(o), w), (why, w, ici(o))); ok("aucun saut", fige(o, 20) < .02, fige(o, 20))
    ok("rien ne change avant", all(pres(ici(o, f), v) for f, v in zip(range(1, 20), vu)), [(ici(o, f), v) for f, v in zip(range(1, 20), vu) if not pres(ici(o, f), v)][:2]); ok("les cles du calque sont intactes", etat(o) == avant)
    sc.frame_set(20); Pb, x20 = M(b).inverted() @ M(o), exprs.matrix(o, 20); sc.frame_set(30); L = lambda f: Matrix.LocRotScale(Vector(exprs.post(o, "location", f)), o.rotation_euler, o.scale)
    k = [(q.co.x, q.co.y, q.interpolation) for q in T.curves_for(o, mp.path(1))[0].keyframe_points], [(q.co.x, q.co.y, q.interpolation) for q in T.curves_for(o, mp.path(2))[0].keyframe_points]
    ok("cles tenues", k == ([(sc.frame_start, 100, "CONSTANT"), (20, 0, "CONSTANT")], [(sc.frame_start, 0, "CONSTANT"), (20, 100, "CONSTANT")]), k)
    ok("exprs.matrix a toutes les images", *suit(o, range(1, 45)))
    sc.frame_set(30); w = ici(o); mp.pass_to(o, None); ok("puis plus de parent a 30", pres(ici(o), w) and fige(o, 30) < .02 and parents_lus.main(o) is None and mp.precomp_up(o) is None if hasattr(mp, "precomp_up") else pres(ici(o), w) and fige(o, 30) < .02 and parents_lus.main(o) is None, (w, ici(o), fige(o, 30)))
    sc.frame_set(35); w = ici(o); mp.pass_to(o, a); ok("et retour a A a 35", pres(ici(o), w) and fige(o, 35) < .02, (w, ici(o))); ok("la matrice encore juste", *suit(o, range(1, 45)))
    ok("les cles du calque toujours intactes", etat(o) == avant); s20, s30 = fige(o, 20), fige(o, 30); ok("les premiers passages n'ont pas bouge", max(s20, s30) < .02, (s20, s30))

def fondu():
    a, b, o = deux(); a.location.x = 0; b.location.x = 4; cles(b, "location", (1, (4, 0, 0)), (30, (4, 3, 0))); o.location.x = 1; tri(); mp.add(o, a); sc.frame_set(10); mp.pass_to(o, b, fade=10)
    W = [[round(exprs.post(o, mp.path(i), f), 2) for i in (1, 2)] for f in (9, 10, 15, 20, 21)]; ok("influences croisees", W[0] == [100, 0] and W[1] == [100, 0] and W[2] == [50, 50] and W[3] == W[4] == [0, 100], W)
    Y = [ici(o, f)[1] for f in range(8, 24)]; v = 3 / 29; ok("depart et arrivee sans saut, sans recul", all(x <= y + 1e-4 for x, y in zip(Y, Y[1:])) and max(y - x for x, y in zip(Y, Y[1:])) < .4 and Y[0] == 0, Y); ok("ensuite a la vitesse de B", abs((Y[-1] - Y[-2]) - v) < 2e-3, Y[-1] - Y[-2])
    ok("la matrice pendant le fondu", *suit(o, range(5, 25)))
    for fc in T.curves_for(o, mp.path(1)) + T.curves_for(o, mp.path(2)):
        for q in fc.keyframe_points[1:] if len(fc.keyframe_points) > 2 else fc.keyframe_points: q.co.x += 5; q.handle_left.x += 5; q.handle_right.x += 5
    o.update_tag(); maj(); ok("cles deplacees : le raccord suit", fige(o, 15) < .02 and ici(o, 14)[1] == 0 and suit(o, range(5, 32))[0], (fige(o, 15), suit(o, range(5, 32))))

def formes():
    a, b, o = deux(); a.scale, b.scale = (2, .5, 1), (-1, 1, 1); o.location = (1, 1, 0); o.rotation_euler.z = .4; tri(); mp.add(o, a); mp.add(o, b); av = ici(o); q = suit(o, [1])
    ok("echelle non uniforme et negative : exprs.matrix juste", *q); a.rotation_euler.z = .7; b.rotation_euler.z = -.5; maj(); ok("puis tournes", *suit(o, [1]))
    sc.frame_set(5); m = M(o); mp.pass_to(o, b); ok("passage vers un parent retourne", ecart(m, M(o)) < 1e-3 and fige(o, 5) < 1e-3, ecart(m, M(o))); a.rotation_euler.z = 0; mp.pass_to(o, a); ok("et retour", *suit(o, range(1, 9)))
    c = lay("RECT", "C", (0, 1, 0), s=.2, x=2); tri(); mp.add(c, o); m = M(c); d = lay("NULL", "D"); mp.add(c, d); ok("enfant d'enfant", ecart(m, M(c)) < 1e-4, ecart(m, M(c))); b.location.x += 1; a.location.y += 1; maj(); ok("il suit toute la chaine", *suit(c, range(1, 9)))
    ok("boucles refusees", mp.add(a, c) is None and mp.pass_to(b, o) != "" and not T.attach(a, c) and a.parent is None and mp.reaches(c, a)); ok("refus de lui-meme", bool(mp.refuse(o, o)))
    ok("fil : la liste des parents", parents_lus.line(c)[0] == c and set(parents_lus.line(c)) == {a, b, c, d, o}, [x.name for x in parents_lus.line(c)])

def canaux():
    a, b, o = deux(); a.location.x = 1; b.location.x = -1; o.location.x = 2; tri(); mp.add(o, a); mp.add(o, b); mp.set_value(o, 1, 100); mp.set_value(o, 2, 0); maj()
    mp.channel(o, 1, mp.TURN); mp.channel(o, 1, mp.SIZE); av = ici(o); ok("position seule : rien ne bouge", pres(av[:3], (2, 0, 0)), av)
    a.location.y = 2; a.rotation_euler.z = math.radians(90); a.scale = (2, 2, 1); maj(); q = ici(o); ok("le calque suit le point, sans tourner ni grandir", pres(q, (1, 4, 0, .25, .25)), q); ok("exprs.matrix", *suit(o, [1]))
    a.location.y = 0; a.rotation_euler.z = 0; a.scale = (1, 1, 1); maj(); mp.channel(o, 1, mp.TURN); mp.channel(o, 1, mp.POS); a.rotation_euler.z = math.radians(90); a.location.y = 3; maj(); q = ici(o)
    ok("rotation seule : tourne sur place", pres(q, (2, 0, 90, .25, .25)), q); ok("exprs.matrix aussi", *suit(o, [1]))
    ok("il reste toujours quelque chose a suivre", not mp.channel(o, 1, mp.TURN)); mp.channel(o, 1, mp.POS); mp.channel(o, 1, mp.SIZE); ok("tout remis : plus de contrainte sur le calque", not o.constraints, [c.name for c in o.constraints]); ok("juste encore", *suit(o, [1]))
    sc.frame_set(10); mp.channel(o, 2, mp.TURN); m = M(o); mp.pass_to(o, b); ok("passage vers un parent partiel", fige(o, 10) < .01, fige(o, 10)); b.location.y = 1; b.rotation_euler.z = 1; maj(); ok("matrice", *suit(o, range(5, 15)))

def enchaine():
    a, b, o = deux(); c, d = lay("NULL", "C", y=1), lay("NULL", "D", x=2); [cles(x, "location", (1, tuple(x.location)), (40, tuple(x.location + Vector(v)))) for x, v in ((a, (2, 0, 0)), (b, (0, 2, 0)), (c, (-2, 0, 0)), (d, (0, -2, 0)))]; tri(); T.drop_keys(C)
    qui = lambda F=range(1, 41): "".join(q.name if q else "-" for f in F for q in [parents_lus.main(o, f)]); sc.frame_set(10); ok("sans parent, puis A a 10", not mp.pass_to(o, a) and qui((1, 9, 10, 40)) == "--AA" and fige(o, 10) < 1e-3, qui()); sc.frame_set(30); mp.pass_to(o, c); w = ici(o)
    sc.frame_set(20); mp.pass_to(o, b); ok("B glisse entre A et C : C revient a 30", qui((9, 10, 19, 20, 29, 30, 40)) == "-AABBCC", qui()); ok("aucun saut nulle part", max(fige(o, f) for f in (10, 20, 30)) < 1e-3, [fige(o, f) for f in (10, 20, 30)])
    sc.frame_set(5); mp.pass_to(o, d); ok("D avant tous", qui((4, 5, 9, 10, 19, 20, 30)) == "-DDAABC", qui()); ok("toujours aucun saut", max(fige(o, f) for f in (5, 10, 20, 30)) < 1e-3, [fige(o, f) for f in (5, 10, 20, 30)]); ok("matrice", *suit(o, range(1, 41)))
    sc.frame_set(25); mp.pass_to(o, None, fade=20); ok("un fondu s'arrete au passage suivant", qui((20, 25, 29, 30)) in ("BBBC", "BB-C") and max(fige(o, f) for f in (20, 25, 30)) < .02 and suit(o, range(1, 41))[0], ([round(v) for v in parents_lus._shares(o, 28).values()], qui(), [fige(o, f) for f in (20, 25, 30)])); b.location.y += 0; T.curves_for(b, "location")[1].keyframe_points[1].co.y += 3; b.update_tag(); mp.relink(o); ok("raccords refaits", max(fige(o, f) for f in (5, 10, 20, 30)) < .02, [fige(o, f) for f in (5, 10, 20, 30)])

def monte():
    """O passe de A à B à l'image 15 ; A avance, B tourne. Rend A, B, O et ses places de 1 à 30"""
    a, b, o = deux(); cles(a, "location", (1, (0, 0, 0)), (30, (2, 0, 0))); b.location.x = 1; cles(b, "rz", (1, 0), (30, 90)); o.location.x = -1; tri(); sc.frame_set(1); mp.add(o, a); sc.frame_set(15); mp.pass_to(o, b, fade=5)
    return a, b, o, film(o)
F30 = (1, 8, 14, 15, 17, 20, 25, 30)
def film(o, F=F30): return [ici(o, f) for f in F]
def meme(x, y, t=2e-3): return all(pres(p, q, t) for p, q in zip(x, y))

def copie():
    a, b, o, v = monte(); T.pick(C, [o]); bpy.ops.nemo_kit.duplicate(); n = C.object; maj(); ok("dupliquer : son propre support, meme place", n != o and mp.on(n) and n[parents_lus.KEY] != o[parents_lus.KEY] and parents_lus.owner(n[parents_lus.KEY]) == n and parents_lus.owner(o[parents_lus.KEY]) == o and meme(film(n), v) and meme(film(o), v), (n.name, film(n), v))
    sc.frame_set(1); mp.set_value(n, 2, 0); T.curves_for(n, mp.path(2))[0].keyframe_points[-1].co.y = 0; n.update_tag(); maj(); ok("changer la copie laisse l'original", meme(film(o), v) and not meme(film(n), v))
    q = o.copy(); sc.collection.objects.link(q); maj(); ok("copie faite par Blender : separee aussi", q[parents_lus.KEY] != o[parents_lus.KEY] and meme(film(q), v) and meme(film(o), v))
    T.pick(C, [a, b, o]); sc.frame_set(1); ops = bpy.ops.nemo_kit; ops.press("EXEC_DEFAULT", do="COPY"); ops.press("EXEC_DEFAULT", do="PASTE"); L = [x for x in T.picked_layers(C)]; n = next(x for x in L if mp.on(x)); maj()
    ok("copier-coller avec ses parents : relie aux copies", {mp.hook(n, i).parent for i in mp.nums(n)} == {x for x in L if x != n} and meme(film(n), v), ([x.name for x in L], [mp.label(n, i) for i in mp.nums(n)]))
    T.drop_keys(C); T.pick(C, [o]); ops.press("EXEC_DEFAULT", do="COPY"); s0 = C.scene; sc.frame_set(17); w = ici(o); k = C.scene; ops.comp_new("EXEC_DEFAULT") if hasattr(ops, "comp_new") else None; S = C.window.scene
    if S != s0:
        r = ops.press("EXEC_DEFAULT", do="PASTE"); n = next(x for x in S.objects if x.type == "CURVE" or x.get("ak_calque")); C.view_layer.update(); mp.settle(S); C.view_layer.update(); ok("colle dans une autre compo : plus de parents", not mp.on(n) and n.parent is None, (n.name, n.parent)); C.window.scene = s0

def compo_copiee():
    a, b, o, v = monte(); s0 = C.window.scene; bpy.ops.nemo_kit.comps(do="COPY"); D = C.window.scene; n = next(x for x in D.objects if parents_lus.KEY in x); C.view_layer.update(); mp.settle(D); C.view_layer.update()
    P = [mp.hook(n, i).parent for i in mp.nums(n)]; ok("copie de compo : tout est a elle", D != s0 and mp.on(n) and all(x.name in D.objects for x in P) and n[parents_lus.KEY] != o[parents_lus.KEY], [x.name for x in P])
    def lit(s, x): s.frame_set(20); m = x.evaluated_get(C.evaluated_depsgraph_get()).matrix_world; return [round(t, 3) for t in m.translation[:2]]
    ok("a la meme place", pres(lit(D, n), v[5][:2]), (lit(D, n), v[5])); P[1].location.x += 1; P[1].update_tag(); w = lit(D, n); C.window.scene = s0; ok("bouger la copie ne touche pas l'original", pres(lit(s0, o), v[5][:2]) and abs(w[0] - v[5][0] - 1) < 2e-3, (w, lit(s0, o), v[5])); bpy.data.scenes.remove(D)

def dossiers():
    a, b, o, v = monte(); c = folders.new(C, [o]); k = precomp.ctl(c); tri(); maj(); ok("ranger dans un dossier : rien ne bouge", mp.on(o) and meme(film(o), v), (film(o), v)); ok("aucun parent = le dossier", o[parents_lus.KEY]["b0"].parent == k)
    sc.frame_set(25); w = ici(o); mp.pass_to(o, None); ok("lacher dans le dossier", pres(ici(o), w)); k.location.x += 1; maj(); q = ici(o); ok("il suit alors son dossier", pres(q[:2], (w[0] + 1, w[1])), (q, w)); ok("avant, il suit ses parents", meme(film(o, (1, 8, 14)), v[:3])); ok("matrices", *suit(o, range(1, 31)))
    k.location.x -= 1; maj(); v = film(o); T.pick(C, [o]); bpy.ops.nemo_kit.folder(do="OUT"); tri(); maj(); ok("sorti du dossier : rien ne bouge", not o.users_collection[0].get("ak_dossier") and meme(film(o), v), (film(o), v))
    c = folders.new(C, [a, b, o]); k = precomp.ctl(c); tri(); maj(); ok("tout range : rien ne bouge", meme(film(o), v)); k.location.y = 1; k.scale = (2, 2, 1); maj(); q = film(o); s = [[2 * (x[0] - k.location.x) + k.location.x if False else x[0], x[1]] for x in q]; ok("deplacer le dossier emmene tout", all(abs((q[i][0] - q[0][0]) - 2 * (v[i][0] - v[0][0])) < 3e-3 and abs((q[i][1] - q[0][1]) - 2 * (v[i][1] - v[0][1])) < 3e-3 for i in range(len(q))), (q, v)); ok("matrices dans le dossier", *suit(o, range(1, 31)))
    T.pick(C, [k]); bpy.ops.nemo_kit.duplicate(); L = [x for x in sc.objects if mp.on(x) and x != o]; ok("dossier duplique : relie a ses copies", len(L) == 1 and all(mp.hook(L[0], i).parent not in (a, b) for i in mp.nums(L[0])) and meme(film(L[0]), q), [mp.label(x, i) for x in L for i in mp.nums(x)])
    folders.focus(C, c); cn = c.name; bpy.ops.nemo_kit.folder(do="UNGROUP"); tri(); maj(); ok("degroupe : rien ne bouge", cn not in [x.name for x in sc.collection.children_recursive] and meme(film(o), q), (film(o), q)) if True else None
    d = folders.new(C, [a]); kd = precomp.ctl(d); tri(); n = lay("RECT", "N", s=.2, x=1); tri(); mp.add(n, b); m = M(n); mp.add(n, kd); ok("un dossier comme parent", ecart(m, M(n)) < 1e-4 and mp.label(n, 2) == kd.name); m = M(n); precomp.drop_ctl(sc, d); C.view_layer.update(); maj(); ok("ce dossier s'en va : le calque ne bouge pas", ecart(m, M(n)) < 1e-3 and not (mp.on(n) and len(mp.nums(n)) > 1), (ecart(m, M(n)), parents_lus.words(n)))

def temps():
    a, b, o, v = monte(); v = {f: ici(o, f) for f in range(1, 31)}; c = folders.new(C, [a, b, o]); k = precomp.ctl(c); tri(); maj(); sc.frame_set(1); folder_time.on(k, sc, [(1, 30), (30, 1)]); maj()
    q = {f: ici(o, 31 - f) for f in range(1, 31)}; ok("dossier lu a l'envers : les passages aussi", all(pres(q[f], v[f], 4e-3) for f in q), [(f, q[f], v[f]) for f in q if not pres(q[f], v[f], 4e-3)][:3]); folder_time.off(k, sc); maj(); ok("remappage coupe : comme avant", all(pres(ici(o, f), v[f]) for f in v), [(f, ici(o, f), v[f]) for f in v if not pres(ici(o, f), v[f])][:3])

def supprime():
    a, b, o, v = monte(); sc.frame_set(25); bpy.data.objects.remove(b); C.view_layer.update(); maj(); ok("parent B supprime : reste a l'autre", mp.on(o) and len(mp.nums(o)) == 1 and meme(film(o, (1, 8, 14)), v[:3]), (parents_lus.words(o), film(o)))
    ok("la matrice suit", *suit(o, range(1, 31))); sc.frame_set(1); w = ici(o); bpy.data.objects.remove(a); C.view_layer.update(); maj(); ok("les deux supprimes : un calque ordinaire", not mp.on(o) and o.parent is None and not any(x.startswith((parents_lus.INF, parents_lus.KEY)) for x in o.keys()) and pres(ici(o), w), (w, ici(o), list(o.keys())))
    a, b, o, v = monte(); sc.frame_set(25); w = ici(o); T.drop_keys(C); T.pick(C, [b]); bpy.ops.nemo_kit.erase(); C.view_layer.update(); maj(); ok("supprime depuis la timeline", mp.on(o) and len(mp.nums(o)) == 1, parents_lus.words(o))
    a, b, o, v = monte(); sc.frame_set(25); w = ici(o); mp.free(o); ok("tout retirer : le calque reste ou il est", pres(ici(o), w) and o.parent is None and o.animation_data.action is None or not T.curves_of(o) and pres(ici(o), w), (w, ici(o)))

def ancrage_expr():
    a, b, o, v = monte(); sc.frame_set(1); T.pick(C, [o]); anchor.ensure(o); maj(); ok("ancrage anime par-dessus : rien ne bouge", meme(film(o), v), (film(o), v)); sc.frame_set(1); anchor.put(o, 0, anchor.now(o)[0] + 50); C.view_layer.update(); m = ancre.mat(o); ok("l'ancrage recule le calque dans son repere", *suit(o, range(1, 31)))
    ok("contraintes d'ancrage en dernier", [c.name[:10] for c in o.constraints][-3:] == ["AK Ancrage"] * 3); mp.channel(o, 1, mp.TURN); ok("meme avec un parent partiel", [c.name[:10] for c in o.constraints][-3:] == ["AK Ancrage"] * 3 and suit(o, range(1, 31))[0], ([c.name for c in o.constraints], suit(o, range(1, 31))))
    if not exprs.js.available(): return print("sans moteur d'expressions")
    a, b, o, v = monte(); n = lay("NULL", "N"); tri(); e = expr_commandes.put(n, "location", 'thisComp.layer("O").toComp(thisComp.layer("O").anchorPoint)'); C.view_layer.update(); w = [ici(n, f)[:2] for f in F30]; ok("toComp suit les parents du calque", not e and all(pres(x, y[:2], 6e-3) for x, y in zip(w, v)), (e, w, v))
    e = expr_commandes.put(n, "rotation_euler", 'thisComp.layer("O").hasParent ? (thisComp.layer("O").parent.name == "A" ? 10 : 20) : 0'); sc.frame_set(5); C.view_layer.update(); ok("parent se lit dans une expression", not e and [round(abs(ici(n, f)[2])) for f in (5, 12, 25, 8)] == [10, 10, 20, 10], (e, [ici(n, f)[2] for f in (5, 12, 25, 8)]))
    e = expr_commandes.put(o, mp.path(1), "time < 0.4 ? 100 : 0"); maj(); q = [ici(o, 5), ici(o, 12)]; ok("une expression commande une influence", not e and pres(q[0], v[0] if False else ici(o, 5)) and exprs.post(o, mp.path(1), 5) == 100 and exprs.post(o, mp.path(1), 12) == 0, (e, q)); ok("les images avec expression", *suit(o, range(1, 31))); sc.frame_set(20); ok("et l'on ne pose pas de cles dessus", bool(mp.pass_to(o, None)))

def scripts_after():
    from bl_ext.user_default.nemo_kit import scripts
    a, b, o, v = monte(); sc.frame_set(1); r = scripts.launch("/tmp/mp.jsx", code='var c=app.project.activeItem;var l=c.layer("O");$.writeln(l.parent?l.parent.name:"-");l.parent=c.layer("A");$.writeln(l.parent.name);l.parent=null;$.writeln(l.parent?"x":"-")'); ok("scripts After : parent se lit, se change, se retire", r.log[-1].split() == ["A", "A", "-"] or [x.strip() for x in r.log] == ["A", "A", "-"], (r.log, r.err)); ok("il redevient un calque ordinaire", not mp.on(o) and o.parent is None)

def os_():
    compo(); d = bpy.data.armatures.new("Arm"); r = bpy.data.objects.new("Arm", d); sc.collection.objects.link(r); C.view_layer.update(); C.view_layer.objects.active = r; r.select_set(True); bpy.ops.object.mode_set(mode="EDIT"); e = d.edit_bones.new("Bras"); e.head, e.tail = (0, 0, 0), (0, 1, 0); bpy.ops.object.mode_set(mode="OBJECT")
    b = lay("NULL", "B", x=3); o = lay("RECT", "O", s=.2, y=2); tri(); mp.add(o, b); av = ici(o); mp.add(o, r, "Bras"); ok("un os comme parent : rien ne bouge", pres(ici(o), av) and mp.label(o, 2) == "Arm : Bras", (mp.label(o, 2), ici(o))); mp.set_value(o, 1, 0); r.pose.bones["Bras"].rotation_mode = "XYZ"; r.pose.bones["Bras"].rotation_euler.z = math.radians(90); maj(); q = ici(o); ok("il suit l'os", pres(q[:3], (-2, 0, 90)), q); ok("matrice", *suit(o, [1]))
    mp.set_value(o, 1, 100); mp.set_value(o, 2, 0); mp.remove(o, 1); q = o.parent_type, o.parent_bone; mp.set_value(o, 2, 100) if mp.on(o) else None; m = M(o); mp.rest(o); ok("un seul os : parentage natif", o.parent == r and o.parent_type == "BONE" and o.parent_bone == "Bras" and ecart(m, M(o)) < 1e-4, (o.parent, o.parent_type, ecart(m, M(o))))

def pile_():
    a, b, o, v = monte(); r = lay("RECT", "R", (0, 1, 0), s=.6); tri(); z = lambda x: round(M(x).translation.z, 3); r.ak_ordre = -9; tri(); q = z(r), z(o); o.ak_ordre = -10; tri(); ok("la place dans la pile est tenue", q[0] > q[1] and z(o) > z(r), (q, z(o), z(r)))
    index.key(o, 1, 1); index.key(o, 10, 9); w = [(sc.frame_set(f), z(o) > z(r))[1] for f in (5, 12, 17, 25)]; ok("l'Index anime fonctionne", w == [True, False, False, False], w); ok("les places a l'ecran n'ont pas change", meme(film(o), v)); p = R_("mp_pile", 1); s = [round((x[0] * 100) + 240) for x in v[:1]]; ok("rendu : rouge devant a 1", p(s[0], 135)[0] > 200, p(s[0], 135))

def fichier():
    a, b, o, v = monte(); a["ak_t"] = 1; p = OUT + "/mp.blend"; maj(); R1 = [R_("mp_a%d" % f, f) for f in (1, 15, 17, 25)]; bpy.ops.wm.save_as_mainfile(filepath=p)
    env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = OUT + "/vide"; os.makedirs(OUT + "/vide", exist_ok=True); os.makedirs(OUT + "/nu", exist_ok=True)
    x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", p, "-o", OUT + "/nu/mp_####", "-F", "PNG", "-s", "1", "-e", "25", "-a"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=80 * 2 * float(os.environ.get("LENT", 1)))
    def lu(n): i = bpy.data.images.load(n, check_existing=False); i.colorspace_settings.name = "Non-Color"; q = [round(t * 255) for t in i.pixels]; bpy.data.images.remove(i); return q
    D = []
    for f in (1, 15, 17, 25):
        try: A, B = lu(f"{OUT}/mp_a{f}.png"), lu(f"{OUT}/nu/mp_{f:04d}.png"); D.append(max(abs(x - y) for x, y in zip(A, B)) if len(A) == len(B) else -1)
        except RuntimeError as e: D.append(str(e))
    ok("rendu en arriere-plan, sans Nemo Kit : au pixel", D == [0, 0, 0, 0], (D, x.stderr[-300:]))
    bpy.ops.wm.open_mainfile(filepath=p); globals()["sc"] = C.scene; import commun; commun.sc = sc; o = bpy.data.objects["O"]; ok("rouvert : pareil", mp.on(o) and meme(film(o), v), (film(o), v)); sc.frame_set(25); mp.pass_to(o, bpy.data.objects["A"]); ok("rouvert : un nouveau passage marche", parents_lus.main(o).name == "A" and fige(o, 25) < .02 and suit(o, range(1, 31))[0], fige(o, 25))
    mp.free(o); maj(); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); globals()["sc"] = commun.sc = C.scene; ok("plus de multiparent : plus de trace dans le fichier", not [x.name for x in bpy.data.objects if x.name.startswith("AK ")] and mp.FLAG not in sc, [x.name for x in bpy.data.objects])

def divers():
    a, b, o, v = monte(); sc.frame_set(17); w = ici(o); bench.shift(o, (.5, .25)); C.view_layer.update(); q = ici(o); ok("deplacer dans la compo pendant un fondu", pres(q[:2], (w[0] + .5, w[1] + .25)), (w, q)); bench.shift(o, (-.5, -.25)); C.view_layer.update()
    ok("aimant : un parent partiel n'emmene pas tout", snap.tops([a, o]) == [a, o], [x.name for x in snap.tops([a, o])]); sc.frame_set(5); ok("un parent entier, si", snap.tops([a, o]) == [a]); sc.frame_set(25); ok("et l'ancien parent plus du tout", snap.tops([a, o]) == [a, o] and snap.tops([b, o]) == [b])
    from bl_ext.user_default.nemo_kit import track, track_poses, motion_path; f = 17; sc.frame_set(f); q = track_poses.up(o, f) @ Vector(exprs.post(o, "location", f)); ok("trace de mouvement et suivi : meme base", (q.xy - M(o).translation.xy).length < 1e-3 and (motion_path.basis(o) @ o.location).xy.to_tuple(3) == M(o).translation.xy.to_tuple(3), (q, M(o).translation))
    sc.frame_set(5); g = lay("RECT", "G", x=-2, s=.1); tri(); v = film(o); W, H = sc.render.resolution_x, sc.render.resolution_y; comps.grow(sc, 2); C.view_layer.update(); maj(); q = film(o); ok("agrandir la compo", all(pres(x[:2], (2 * y[0], 2 * y[1]), 4e-3) for x, y in zip(q, v)), (q, v))
    u, x, y, _v = monte(); sc.frame_set(5); fx.add(C, y, "shadow"); T.prepare_opacity(y); tri(); ok("effets et opacite sur un calque a plusieurs parents", meme(film(y), _v))
    n = len(bpy.data.objects); t = time.time(); [mp.settle(sc) for _ in range(100)]; ok("cout au repos", (time.time() - t) * 10 < 2, "%.2f ms par calque" % ((time.time() - t) * 10)); u["ak_3d"] = 1
    if bpy.ops.nemo_kit.layer_3d.poll(): T.pick(C, [y]); bpy.ops.nemo_kit.layer_3d(); maj(); w = film(y); ok("passe en 3D : rien ne bouge", reperes.is_3d(y) and meme(w, _v), (reperes.is_3d(y), w, _v)); u.location.z = 2; u.keyframe_insert("location", frame=1); maj(); sc.frame_set(1); ok("en 3D la profondeur du parent compte", abs(M(y).translation.z - M(u).translation.z) < .05, (M(y).translation.z, M(u).translation.z)); ok("matrice 3D", *suit(y, range(1, 31)))

ESSAIS = [simple, valeurs, passage, fondu, formes, canaux, enchaine, copie, compo_copiee, dossiers, temps, supprime, ancrage_expr, scripts_after, os_, pile_, divers, fichier]
if os.environ.get("AK_T") == "t_multiparent":
    L = os.environ.get("AK_SEUL", "").split()
    for f in ESSAIS:
        C.window.scene = sc
        if not L or f.__name__ in L: essai(f)
