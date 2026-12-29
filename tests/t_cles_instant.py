"""Caler les clés choisies sur la tête de lecture, et les jouer à l'envers : par calque, par propriété, d'un bloc"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import tl_keys, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
def lay(nom):
    A.add_layer(kind="RECT", color=(1, .4, 0)); o = C.object; o.name = nom; return o
def cles(o, *V, p="location"):
    for f, v in V: getattr(o, p)[0] = v; o.keyframe_insert(p, frame=f)
def K(o, p="location"): return [(round(k.co.x, 2), round(k.co.y, 2)) for fc in T.curves_for(o, p) if fc.array_index == 0 for k in fc.keyframe_points]
def F(o, p="location"): return [f for f, _v in K(o, p)]
def prend(*L, si=lambda fc, k: True):
    C.view_layer.update(); T.pick(C, list(L)); T.drop_keys(C)
    for o in L:
        for fc in T.all_curves([o]):
            for k in fc.keyframe_points: k.select_control_point = si(fc, k)
def essai(f):
    try: compo(640, 360); sc.frame_start, sc.frame_end = 0, 200; sc.frame_set(0); f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
def deux():
    a, b = lay("A"), lay("B"); cles(a, (10, 1), (20, 2)); cles(a, (14, 1), (24, 2), p="scale"); cles(b, (15, 3), (35, 4)); return a, b
def premiere():
    a, b = deux(); prend(a, b); sc.frame_set(50); A.keys_here(mode="FIRST")
    ok("chaque calque commence à la tête de lecture, ses écarts gardés", F(a) == [50, 60] and F(a, "scale") == [54, 64] and F(b) == [50, 70], (F(a), F(a, "scale"), F(b)))
    ok("X, Y et Z ensemble", {tuple(round(k.co.x) for k in fc.keyframe_points) for fc in T.curves_for(a, "location")} == {(50, 60)})
    ok("les clés restent choisies", len({o.name for o, _f, _k in T.picked_keys_by_layer(C)}) == 2)
    A.keys_here(mode="FIRST"); ok("une seconde fois : chaque propriété", F(a) == [50, 60] and F(a, "scale") == [50, 60] and F(b) == [50, 70], F(a, "scale"))
    A.keys_here(mode="FIRST"); ok("une troisième : plus rien ne bouge", F(a) == [50, 60] and F(a, "scale") == [50, 60])
def derniere():
    a, b = deux(); prend(a, b); sc.frame_set(100); A.keys_here(mode="LAST")
    ok("chaque calque finit à la tête de lecture", F(a) == [86, 96] and F(a, "scale") == [90, 100] and F(b) == [80, 100], (F(a), F(a, "scale"), F(b)))
def bloc():
    a, b = deux(); prend(a, b); sc.frame_set(0); A.keys_here(mode="BLOCK")
    ok("d'un bloc : les décalages restent", F(a) == [0, 10] and F(a, "scale") == [4, 14] and F(b) == [5, 25], (F(a), F(a, "scale"), F(b)))
def une_partie():
    a, b = deux(); prend(a, si=lambda fc, k: fc.data_path == "location" and k.co.x > 15); sc.frame_set(40); A.keys_here(mode="FIRST")
    ok("seules les clés choisies bougent", F(a) == [10, 40] and F(a, "scale") == [14, 24], (F(a), F(a, "scale")))
    sc.frame_set(10); A.keys_here(mode="FIRST"); ok("sur une autre clé : elle la remplace", K(a) == [(10, 2)], K(a))
    T.drop_keys(C); ok("rien de choisi : rien", A.keys_here(mode="FIRST") == {"CANCELLED"} and A.keys_flip(mode="ALL") == {"CANCELLED"})
def envers():
    a, b = deux(); C.view_layer.update()
    for fc in T.curves_for(a, "location"): tl_keys.ease(fc, fc.keyframe_points[0], "OUT", 80); fc.update()
    L = lambda: {f: [fc.evaluate(f) for o in (a, b) for fc in T.all_curves([o])] for f in range(10, 36)}
    v = L(); prend(a, b); A.keys_flip(mode="ALL"); w = L()
    ok("le film à l'envers, image pour image", all(abs(x - y) < 1e-3 for f in v for x, y in zip(v[f], w[45 - f])), max(abs(x - y) for f in v for x, y in zip(v[f], w[45 - f])))
    ok("le dernier parti part en premier", F(b) == [10, 30] and F(a) == [25, 35] and F(a, "scale") == [21, 31], (F(a), F(a, "scale"), F(b)))
    A.keys_flip(mode="ALL"); w = L(); ok("deux fois : comme avant", all(abs(x - y) < 1e-3 for f in v for x, y in zip(v[f], w[f])))
def chacun():
    a, b = deux(); prend(a, b); A.keys_flip(mode="LAYER")
    ok("chaque calque à sa place", K(a) == [(14, 2), (24, 1)] and K(a, "scale") == [(10, 2), (20, 1)] and K(b) == [(15, 4), (35, 3)], (K(a), K(a, "scale"), K(b)))
def paliers():
    a = lay("A"); cles(a, (0, 1), (10, 2), (30, 3))
    for fc in T.curves_for(a, "location"):
        fc.keyframe_points[0].interpolation = "CONSTANT"; fc.keyframe_points[1].interpolation = "LINEAR"
    prend(a); A.keys_flip(mode="ALL"); fc = T.curves_for(a, "location")[0]
    ok("les formes suivent leur tronçon", [k.interpolation for k in fc.keyframe_points][:2] == ["LINEAR", "CONSTANT"] and F(a) == [0, 20, 30], ([k.interpolation for k in fc.keyframe_points], F(a)))
def compo_posee():
    a, b = deux(); prend(b); A.comp(do="NEW", name="Dedans"); k = C.object; T.move_span(k, 30, True); C.view_layer.update(); sc.frame_set(80); T.here(C, k)
    d = next((o for o in T.layers(C) if o not in (a, k) and T.curves_for(o, "location")), None); ok("la compo posée est décalée", d and T.late(d, "location") == 30, d and T.late(d, "location"))
    if d: prend(a, d); A.keys_here(mode="FIRST"); ok("dans une compo posée décalée : au même instant que les autres", F(a)[0] == 80 and F(d)[0] == 50, (F(a), F(d)))
for f in (premiere, derniere, bloc, une_partie, envers, chacun, paliers, compo_posee): essai(f)
