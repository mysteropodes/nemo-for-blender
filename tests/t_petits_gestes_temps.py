"""Glisser les calques dans le temps au clavier, choisir les clés d'avant, d'après ou de même valeur"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import dossiers_lus as dl, tl_keys, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
def lay(kind, nom, x=0):
    A.add_layer(kind=kind, color=(1, .4, 0)); o = C.object; o.name = nom; o.location.x = x; return o
def choix(*L): C.view_layer.update(); T.pick(C, list(L)); C.view_layer.objects.active = L[0]
def essai(f):
    try: compo(640, 360); sc.frame_set(0); f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
V = lambda o: tuple(T.span_of(o, sc))
X = lambda o, p="location", i=0: [round(k.co.x) for k in T.curves_for(o, p, i)[0].keyframe_points]
def anime(o, L, p="location"):
    for f, v in L: setattr(o, p, v); o.keyframe_insert(p, frame=f)
def temps():
    a, b, c = lay("RECT", "A"), lay("RECT", "B"), lay("RECT", "C"); anime(a, ((5, (0, 0, 0)), (15, (1, 0, 0)))); T.give_span(a, sc); T.set_span(a, 5, 20); T.give_span(b, sc); T.set_span(b, 10, 30); choix(a, b); d = sc.frame_start, sc.frame_end
    A.layers_slide(by=1); ok("une image plus tard, avec les cles", V(a) == (6, 21) and V(b) == (11, 31) and X(a) == [6, 16], (V(a), V(b), X(a))); A.layers_slide(by=-10); ok("dix images plus tot", V(a) == (-4, 11) and X(a) == [-4, 6], (V(a), X(a)))
    A.layers_slide(to="START"); ok("au debut de la compo, chacun", V(a)[0] == V(b)[0] == d[0] and V(a)[1] - V(a)[0] == 15 and V(b)[1] - V(b)[0] == 20, (V(a), V(b), d)); A.layers_slide(to="END"); ok("a la fin de la compo, chacun", V(a)[1] == V(b)[1] == d[1] and X(a)[1] - X(a)[0] == 10, (V(a), V(b), d))
    choix(b, c); A.folder(do="NEW", name="D"); k = C.object; v = V(b); w = V(k); choix(b, k); A.layers_slide(by=3); ok("un dossier et son calque choisis : une seule fois", V(b) == (v[0] + 3, v[1] + 3), (v, V(b)))
    b.hide_select = True; choix(a); v = V(b); A.layers_slide(by=2); ok("un calque verrouille ne bouge pas", V(b) == v)
def cles():
    a, b = lay("RECT", "A"), lay("RECT", "B"); anime(a, ((0, (0, 0, 0)), (10, (1, 0, 0)), (20, (0, 0, 0)), (30, (0, 1, 0)))); anime(a, ((0, (1, 1, 1)), (20, (2, 2, 1))), "scale"); anime(b, ((0, (0, 0, 0)), (20, (1, 0, 0))))
    P = lambda: sorted({(o.name, fc.data_path, round(k.co.x)) for o, fc, k in tl_keys.picked_keys_by_layer(C)})
    def prend(f):
        T.drop_keys(C)
        for fc in T.curves_for(a, "location"):
            for k in fc.keyframe_points:
                if round(k.co.x) == f: tl_keys.pick_key(k)
    choix(a, b); prend(10); A.keys_more(do="BEFORE"); ok("celles d'avant, sur la meme propriete", P() == [("A", "location", f) for f in (0, 10)], P()); prend(10); A.keys_more(do="AFTER"); ok("celles d'apres", P() == [("A", "location", f) for f in (10, 20, 30)], P())
    prend(0); A.keys_more(do="SAME"); ok("celles de meme valeur, X et Y ensemble", P() == [("A", "location", f) for f in (0, 20)], P()); T.drop_keys(C)
    ok("sans cle choisie : rien", A.keys_more(do="SAME") == {"CANCELLED"})
for f in (temps, cles): essai(f)
