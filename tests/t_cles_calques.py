"""Coller sur d'autres calques des clés copiées de plusieurs calques : dans l'ordre de la liste, un pour un"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import caches, cles_vers, dossiers_lus, keylabels, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
def lay(nom, kind="RECT"):
    A.add_layer(kind=kind, color=(1, .4, 0)); o = C.object; o.name = nom; return o
def liste(*L):
    for i, o in enumerate(L): o.ak_ordre = i            # de haut en bas
    C.view_layer.update()
def neuf(noms): L = [lay(n) for n in noms]; liste(*L); return L
def choix(*L): C.view_layer.update(); T.pick(C, list(L))
def cles(o, *V, p="location"):
    for f, v in V: getattr(o, p)[0] = v; o.keyframe_insert(p, frame=f)
def K(o, p="location"): return [(round(k.co.x), round(k.co.y, 2)) for fc in T.curves_for(o, p) if fc.array_index == 0 for k in fc.keyframe_points]
def prend(*L):
    T.drop_keys(C)
    for o in L:
        for fc in T.all_curves([o]):
            for k in fc.keyframe_points: k.select_control_point = True
def copie(*L): prend(*L); return A.press(do="COPY")
def colle(f, *L): choix(*L); sc.frame_set(f); return A.press(do="PASTE")
def essai(f):
    try: compo(640, 360); sc.frame_start, sc.frame_end = 0, 200; sc.frame_set(0); f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
def deux():
    a, b, c, d = L = neuf("ZABC"); cles(a, (0, 1), (10, 2)); cles(b, (5, 3), (15, 4)); return L
def un_pour_un():
    a, b, c, d = deux(); choix(a, b); copie(a, b); colle(20, d, c)
    ok("un pour un, dans l'ordre de la liste, écarts gardés", K(c) == [(20, 1), (30, 2)] and K(d) == [(25, 3), (35, 4)], (K(c), K(d)))
    ok("les calques copiés n'ont pas bougé", K(a) == [(0, 1), (10, 2)] and K(b) == [(5, 3), (15, 4)])
    ok("les clés collées sont choisies, elles seules", {o.name for o, _f, _k in T.picked_keys_by_layer(C)} == {c.name, d.name})
def liste_renversee():
    a, b, c, d = deux(); liste(d, c, b, a); choix(a, b); copie(a, b); colle(20, c, d)
    ok("l'ordre est celui de la liste, pas des noms", K(d) == [(25, 3), (35, 4)] and K(c) == [(20, 1), (30, 2)], (K(c), K(d)))
def les_memes():
    a, b, c, d = deux(); choix(a, b); copie(a, b); colle(50, a, b)
    ok("sur les mêmes", K(a)[2:] == [(50, 1), (60, 2)] and K(b)[2:] == [(55, 3), (65, 4)], (K(a), K(b)))
    colle(80, b); ok("un seul des deux choisi : chacun chez soi", (80, 1) in K(a) and (85, 3) in K(b) and (80, 1) not in K(b))
    colle(110); ok("rien de choisi : chacun chez soi", (110, 1) in K(a) and (115, 3) in K(b))
    choix(a, b, c); copie(a, b); colle(140, a, b, c); ok("un calque sans clé choisi avec eux, choix inchangé depuis la copie : chacun chez soi", (140, 1) in K(a) and not K(c), (K(a), K(c)))
def nombres():
    a, b, c, d = deux(); e = lay("E"); liste(a, b, c, d, e); choix(a, b); copie(a, b); colle(20, c)
    ok("moins de calques choisis : les premiers copiés", K(c) == [(20, 1), (30, 2)] and len(K(b)) == 2 and cles_vers.sans_place(C) == 1, K(c))
    colle(50, c, d, e); ok("plus de calques choisis : on recommence", (50, 1) in K(c) and (55, 3) in K(d) and (50, 1) in K(e) and cles_vers.sans_place(C) == 0, (K(c), K(d), K(e)))
    choix(a); copie(a); colle(100, c, d); ok("un seul copié : sur tous", (100, 1) in K(c) and (100, 1) in K(d))
def chevauche():
    a, b, c, d = deux(); choix(a, b); copie(a, b); colle(50, b, c)
    ok("un calque copié et un autre : dans l'ordre", (50, 1) in K(b) and (55, 3) in K(c) and len(K(a)) == 2, (K(b), K(c)))
def dossier_():
    a, b, c, d = deux(); choix(c, d); A.folder("EXEC_DEFAULT") if A.folder.poll() else None; ok("rangés dans un dossier", any(x[0] == "COLL" for x in dossiers_lus.tree(sc)), [x[0] for x in dossiers_lus.tree(sc)])
    choix(a, b); copie(a, b); colle(20, c, d); rang = [o.name for o in dossiers_lus.ordered(sc) if o in (c, d)]
    ok("dans un dossier : l'ordre de la liste", K(bpy.data.objects[rang[0]])[:1] == [(20, 1)], (rang, K(c), K(d)))
def couleurs():
    a, b, c, d = deux(); choix(a, b)
    for fc in T.curves_for(b, "location"):
        for k in fc.keyframe_points: keylabels.put(k, 3)
    copie(a, b); colle(20, c, d); g = lambda o: {keylabels.get(k) for fc in T.curves_for(o, "location") for k in fc.keyframe_points}
    ok("les couleurs suivent", g(c) == {0} and g(d) == {3}, (g(c), g(d)))
def ancrage():
    from bl_ext.user_default.nemo_kit import anchor
    a, b, c, d = neuf("ABCD")
    for o, v in ((a, 10), (b, 20)):
        anchor.ensure(o); o[anchor.KEY][0] = v; o.keyframe_insert(anchor.PATH, frame=0)
    choix(a, b); copie(a, b); colle(20, c, d); ok("point d'ancrage", K(c, anchor.PATH) == [(20, 10)] and K(d, anchor.PATH) == [(20, 20)], (K(c, anchor.PATH), K(d, anchor.PATH)))
def forme(o, x):
    from mathutils import Vector
    from bl_ext.user_default.nemo_kit import groupes_3d, pen, pen_points
    c = pen_points.new_layer(C, o); groupes_3d.attache(c, o); m = o.matrix_world.inverted()
    pen_points.write(c.data, [{"closed": True, "pts": [[(m @ Vector((x + dx, dy, 0)))] * 3 + [False] for dx, dy in ((-.3, -.3), (.3, -.3), (.3, .3), (-.3, .3))]}])
    pen.cut(type("R", (), {"report": lambda *a: None})(), C, o, c); C.view_layer.update()
def masque_():
    a, b, c, d = neuf("ABCD")
    for o in (a, b, c, d): forme(o, .1)
    F = lambda o: caches.forms(o)[0]
    cles(a, (0, 1)); cles(F(a), (0, 7)); cles(F(b), (5, 8)); choix(a, b); copie(a, b, F(a), F(b)); colle(20, c, d)
    ok("les clés d'un masque vont au masque", K(c) == [(20, 1)] and K(F(c)) == [(20, 7)] and K(F(d)) == [(25, 8)] and not K(d), (K(c), K(F(c)), K(F(d)), K(d)))
    colle(60, a, b); ok("masques : chacun chez soi", (60, 7) in K(F(a)) and (65, 8) in K(F(b)), (K(F(a)), K(F(b))))
def dessins():
    from bl_ext.user_default.nemo_kit import anim2d, drawings, paint
    def neuf2d(nom, *poses):
        o = paint.new_layer(C, nom); lay = o.data.layers[0]
        for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
        for f, n in poses: lay.frames.new(f).drawing.add_strokes([n])
        return o
    def D(o): return [(q.frame_number, len(q.drawing.strokes[0].points)) for q in sorted(o.data.layers[0].frames, key=lambda q: q.frame_number)]
    a, b, c, d = L = [neuf2d(*q) for q in (("DA", (1, 3), (5, 4)), ("DB", (3, 6)), ("DC", (1, 9)), ("DD", (1, 9)))]; liste(*L); C.scene.ak_2d = False
    for o in L: T.show(o, [drawings.PATH])
    cles(a, (1, 5)); choix(a, b); copie(a, b); colle(20, c, d)
    ok("dessins et clés, un pour un", D(c) == [(1, 9), (20, 3), (24, 4)] and D(d) == [(1, 9), (22, 6)] and K(c) == [(20, 5)] and not K(d), (D(c), D(d), K(c), K(d)))
    colle(40, a, b); ok("dessins : chacun chez soi", D(a)[2:] == [(40, 3), (44, 4)] and D(b)[1:] == [(42, 6)], (D(a), D(b)))
    r = lay("Rect"); liste(a, b, r, d, c); colle(60, r, d); ok("un dessin ne va pas sur une forme", (62, 6) in D(d) and K(r) == [(60, 5)], (D(d), K(r)))
def autre_compo():
    global sc
    a, b, c, d = deux(); choix(a, b); copie(a, b); s0 = sc; A.comp_new(comp_name="Autre", preset="CUSTOM", width=640, height=360, fps=25, seconds=8)
    try:
        sc = C.scene; ok("une autre compo", sc != s0); x, y = neuf("XY"); colle(20, x, y); ok("dans une autre compo", K(x) == [(20, 1), (30, 2)] and K(y) == [(25, 3), (35, 4)], (K(x), K(y)))
    finally: C.window.scene = s0; sc = s0
for f in (un_pour_un, liste_renversee, les_memes, nombres, chevauche, dossier_, couleurs, ancrage, masque_, dessins, autre_compo): essai(f)
print("FIN", flush=True)
