"""Manette et curseur créés vides, puis associés aux clés choisies : instants, propriétés, plusieurs calques, plusieurs manettes, retour aux clés, relecture"""
DIT = {"Manette 1 · manche": ("Joystick 1 · stick", "摇杆 1 · 摇杆"), "Curseur 1 · manche": ("Slider 1 · stick", "滑块 1 · 摇杆")}
import sys, os, bpy, traceback; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, poses as Q, poses_faites, fx, exprs, expr_commandes, layers, menus
S = bpy.context.scene; O = bpy.ops.nemo_kit; T = units.T(); C = bpy.context
def neuf(k="RECT", nom="A", x=0): O.add_layer("EXEC_DEFAULT", kind=k, color=(1, 1, 1)); o = C.object; o.name = nom; o.scale = (.1, .1, 1); o.location.x = x; C.view_layer.update(); return o
def choisir(*L):
    for o in S.objects: o.select_set(o in L)
    if L: C.view_layer.objects.active = L[0]
def cles(o, p, i=0): return [(round(k.co.x), round(k.co.y, 3)) for fc in T.curves_for(o, p) if fc.array_index == i for k in fc.keyframe_points]
def pose(o, p, *V):
    for f, v in V: setattr(o, p, v) if not p.startswith('["') else o.__setitem__(p[2:-2], v); o.keyframe_insert(p, frame=f)
def prend(*Z):
    """Z : (calque, propriété, images) dont les clés sont choisies, et rien d'autre"""
    for o in S.objects:
        for fc in T.curves_of(o):
            for k in fc.keyframe_points: k.select_control_point = any(o is a and fc.data_path == p and round(k.co.x) in F for a, p, F in Z)
def va(h, x, y=0): h.location.xy = (x, y); h.update_tag(); S.frame_set(S.frame_current); C.view_layer.update()
def xy(o): return [round(v, 3) for v in o.matrix_world.translation[:2]]
def image(n): r = rendu(n, 10); return [r(x, y) for x in range(5, 800, 26) for y in range(5, 600, 26)]
def vide():
    compo(800, 600); S.frame_end = 100; a, b = neuf(), neuf("ELLIPSE", "B", 1); K0 = None
    O.add_layer(kind="JOY"); h = C.object; O.add_layer(kind="JOY"); h2 = C.object; O.add_layer(kind="SLIDER"); c = C.object
    ok("créées depuis le menu : deux manettes et un curseur, côte à côte, sans rien suivre", [q.parent.name for q in (h, h2, c)] == ["Manette 1", "Manette 2", "Curseur 1"] and abs(h.parent.location.x - h2.parent.location.x) > 1.8 and not Q.followers(C, h) and [q[Q.KIND] for q in (h, c)] == ["JOY", "SLIDER"], [tuple(q.parent.location) for q in (h, h2, c)])
    pose(a, "location", *[(f * 10, p) for f, p in enumerate([(9, 9, 0), (0, 0, 0), (1, 0, 0), (-2, .5, 0), (0, 1, 0), (0, -1, 0), (7, 7, 0)])]); pose(a, "rotation_euler", (10, (0, 0, 0)), (40, (0, 0, 1)))
    pose(b, "scale", *[(f, (s, s, 1)) for f, s in ((10, .1), (20, .3), (30, .1), (40, .5), (50, .1))]); K0 = cles(a, "location"), cles(a, "location", 1), cles(b, "scale"), cles(a, "rotation_euler", 2)
    prend((a, "location", (10, 20, 30)), (a, "location", (10, 20, 30))); choisir(a); r = O.poses(kind="LINK", hand=h.name); ok("manette, trois clés choisies : refus, rien ne change", r == {"CANCELLED"} and not Q.ties(a) and cles(a, "location") == K0[0])
    prend((a, "location", (10, 20, 30, 40, 50)), (b, "scale", (10, 20, 30, 40, 50))); choisir(a, b); r = O.poses(kind="LINK", hand=h.name); ok("deux calques associés à la même manette", r == {"FINISHED"} and Q.followers(C, h) == [q for q in S.objects if q in (a, b)] and C.object is h)
    R = []
    for x, y in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (.5, .5)): va(h, x, y); R.append((*xy(a), round(b.matrix_world.to_scale().x, 3)))
    ok("cinq poses, dans l'ordre du temps, sans la première ni la dernière clé", R == [(0, 0, .1), (1, 0, .3), (-2, .5, .1), (0, 1, .5), (0, -1, .1), (.5, .5, .4)], R); ok("la rotation, non choisie, garde ses clés", cles(a, "rotation_euler", 2) == K0[3])
    pose(h, "location", (0, (0, 0, 0)), (20, (1, 0, 0))); S.frame_set(10); C.view_layer.update(); ok("manette animée : à mi-chemin", xy(a) == [.5, 0], xy(a))
    prend((a, "rotation_euler", (10, 40))); choisir(a); r = O.poses(kind="LINK", hand=c.name); va(c, 0); ok("une autre propriété du même calque suit le curseur", r == {"FINISHED"} and len(Q.ties(a)) == 2 and abs(a.matrix_world.to_euler().z - .5) < .002, (Q.ties(a), a.matrix_world.to_euler().z))
    im1 = image("m_avec"); h.parent.hide_render = h.hide_render = c.hide_render = c.parent.hide_render = True; im2 = image("m_sans"); ok("les manettes ne sont jamais dans l'image", im1 == im2)
    p = OUT + "/manettes.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False); bpy.ops.wm.open_mainfile(filepath=p); refait(); a, b, h, c = (bpy.data.objects[n] for n in ("A", "B", "Manette 1 · manche", "Curseur 1 · manche")); S.frame_set(10); C.view_layer.update(); ok("enregistrer, rouvrir : le même mouvement", xy(a) == [.5, 0] and Q.followers(C, h) == [q for q in S.objects if q in (a, b)], xy(a))
    choisir(c); O.poses_free(do="KEYS"); ok("libérer le curseur seul : la rotation retrouve ses clés, la manette tient toujours la position", cles(a, "rotation_euler", 2) == K0[3] and len(Q.ties(a)) == 1 and not cles(a, "location") and "Curseur 1" in bpy.data.objects, Q.ties(a))
    choisir(h); O.poses_free(do="KEYS"); ok("retrouver les poses : toutes les clés d'avant, même celles qui n'étaient pas choisies", (cles(a, "location"), cles(a, "location", 1), cles(b, "scale")) == K0[:3] and not Q.ties(a) and not Q.ties(b)); ok("la manette créée à la main reste, avec ses clés", "Manette 1" in bpy.data.objects and len(cles(h, "location")) == 2)
    prend((a, "location", (10, 20, 30, 40, 50))); choisir(a); O.poses(kind="LINK", hand=h.name); S.frame_set(10); C.view_layer.update(); m = xy(a); choisir(h); O.poses_free(do="BAKE"); S.frame_set(10); C.view_layer.update(); ok("associée de nouveau, puis convertie en clés : même mouvement", m == [.5, 0] and max(abs(u - v) for u, v in zip(xy(a), m)) < .004 and not Q.ties(a), (m, xy(a), cles(a, "location")))
def refait():
    global S
    S = bpy.context.scene; import commun; commun.sc = S
def curseur():
    compo(800, 600); S.frame_end = 100; a = neuf(); O.add_layer(kind="SLIDER"); c = C.object
    i, j, k = (fx.add(C, a, q) for q in ("menu", "check", "integer")); P = [fx.path(i, "choix"), fx.path(j, "case"), fx.path(k, "entier")]
    for p, V in zip(P, ((1, 3, 2), (0, 1, 0), (-3, 0, 5))): pose(a, p, *zip((0, 10, 20), (float(v) if p == P[1] else v for v in V)))
    prend(*[(a, p, (0, 10, 20)) for p in P]); choisir(a, c); r = O.poses(kind="LINK"); R = []
    for x in (-1, -.5, 0, .5, 1): va(c, x); d = a.evaluated_get(C.evaluated_depsgraph_get()); R.append(tuple(d[p[2:-2]] for p in P))
    ok("curseur sur une liste, une case et un entier : valeurs justes à chaque cran, rien entre deux choix", r == {"FINISHED"} and [R[0], R[2], R[4]] == [(1, 0, -3), (3, 1, 0), (2, 0, 5)] and R[1][:2] == (1, 0) and R[3][:2] == (3, 1), R)
    choisir(c); O.poses_free(do="KEYS"); ok("la liste retrouve ses clés entières", [cles(a, p) for p in P] == [[(0, 1), (10, 3), (20, 2)], [(0, 0), (10, 1), (20, 0)], [(0, -3), (10, 0), (20, 5)]] and type(a[P[0][2:-2]]) is int, [cles(a, p) for p in P])
    pose(c, "location", (0, (-1, 0, 0)), (20, (1, 0, 0))); prend(*[(a, p, (0, 10, 20)) for p in P[:1]]); choisir(a, c); O.poses(kind="LINK"); choisir(c); O.poses_free(do="BAKE"); V = []
    for f in range(0, 21): S.frame_set(f); V.append(a[P[0][2:-2]])
    ok("convertir une liste : peu de clés, tenues", V == [1] * 10 + [3] * 10 + [2] and len(cles(a, P[0])) == 3, (V, cles(a, P[0])))
def tout():
    """Sans clé choisie : comme avant"""
    compo(800, 600); a = neuf(); pose(a, "location", *[(f, (f, 0, 0)) for f in range(5)]); prend(); choisir(a); r = O.poses(kind="JOY"); h = C.object; va(h, -1); ok("aucune clé choisie : toutes celles du calque, comme avant", r == {"FINISHED"} and xy(a)[0] == 2 and h.parent.name == "Manette 1", xy(a)); choisir(h); O.poses_free(do="KEYS"); ok("celle-là s'enlève avec les poses, comme avant", not [o for o in S.objects if Q.KIND in o])
    prend((a, "location", (3,))); choisir(a); r = O.poses(kind="SLIDER"); ok("une seule clé choisie (celle qu'on vient de poser) : toutes comptent", r == {"FINISHED"} and len(__import__("json").loads(a[poses_faites.KEY])["k"][0]["k"]) == 5); h = C.object; choisir(h); O.poses_free(do="KEYS")
    O.add_layer(kind="JOY"); h = C.object; prend((a, "location", range(5))); choisir(h); r = O.poses(kind="LINK"); ok("seule la manette est choisie : les clés choisies disent le calque", r == {"FINISHED"} and Q.followers(C, h) == [a])
    b = neuf(nom="Texte lu", k="TEXT"); e = expr_commandes.put(b, exprs.TEXT, 'Math.round(thisComp.layer("A").transform.xPosition) || Math.round(thisComp.layer("A").transform.position[0])'); va(h, 1); exprs.settle(); t1 = b.data.body; va(h, -1); exprs.settle(); ok("une expression lit ce que mène la manette", t1 != b.data.body, (e, t1, b.data.body))
    ed = bpy.ops.ed; ed.undo_push(message="a"); choisir(h); O.poses_free(do="KEYS"); ed.undo_push(message="b"); ed.undo(); refait(); a = bpy.data.objects["A"]; ok("annuler : la manette tient de nouveau", len(Q.ties(a)) == 1 and not cles(a, "location"))
def copie():
    """Dupliquer la manette, puis le calque mené"""
    compo(800, 600); a = neuf(); pose(a, "location", *[(f, (f, 0, 0)) for f in range(5)]); O.add_layer(kind="JOY"); h = C.object; prend((a, "location", range(5))); choisir(h); O.poses(kind="LINK"); va(h, 1); x = xy(a)[0]
    choisir(h); O.duplicate(); d = C.object; va(d, -1); y = xy(a)[0]; ok("la copie d'une manette est libre, l'ancienne mène toujours", d != h and Q.followers(C, h) == [a] and not Q.followers(C, d) and x == y, (d.name, d.parent and d.parent.name, h.parent.name, x, y, Q.followers(C, d)))
    choisir(a); O.duplicate(); b = C.object; va(h, -1); ok("la copie d'un calque mené suit la même manette", b != a and xy(b) == xy(a) and len(Q.followers(C, h)) == 2, (xy(a), xy(b), Q.followers(C, h)))
for f in (tout, curseur, copie, vide):
    try: f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
print("FIN")
