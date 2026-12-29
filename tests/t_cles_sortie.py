"""La sortie faite de l'entrée, la cascade des clés, et coller seulement l'accélération ou les valeurs"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import cles_cascade, cles_forme, tl_keys, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
def lay(nom):
    A.add_layer(kind="RECT", color=(1, .4, 0)); o = C.object; o.name = nom; return o
def cles(o, *V, p="location"):
    for f, v in V: getattr(o, p)[0] = v; o.keyframe_insert(p, frame=f)
def X(o, p="location"): return next(fc for fc in T.curves_for(o, p) if fc.array_index == 0)
def F(o, p="location"): return [round(k.co.x, 2) for k in X(o, p).keyframe_points]
def V(o, p="location"): return [round(k.co.y, 2) for k in X(o, p).keyframe_points]
def film(o, a, b, p="location"): return [X(o, p).evaluate(f) for f in range(a, b + 1)]
def proche(a, b, e=1e-3): return len(a) == len(b) and all(abs(x - y) < e for x, y in zip(a, b))
def prend(*L, si=lambda fc, k: True):
    C.view_layer.update(); T.pick(C, list(L)); T.drop_keys(C)
    for o in L:
        for fc in T.all_curves([o]):
            for k in fc.keyframe_points: tl_keys.pick_key(k, bool(si(fc, k)))
def adoucit(o, p="location", cote="OUT", n=0, v=80):
    fc = X(o, p); tl_keys.ease(fc, fc.keyframe_points[n], cote, v); fc.update()
def essai(f):
    try: compo(640, 360); sc.frame_start, sc.frame_end = 0, 200; sc.frame_set(0); f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
def deux():
    a, b = lay("A"), lay("B"); cles(a, (10, 1), (20, 2)); cles(b, (15, 3), (35, 4)); return a, b
# ---- la sortie
def sortie():
    a, b = deux(); adoucit(a); C.view_layer.update(); ea, eb = film(a, 0, 40), film(b, 0, 40); prend(a, b); sc.frame_set(100); A.keys_exit(mode="ALL")
    ok("elle part de la tête de lecture, le dernier arrivé en premier", F(b) == [15, 35, 100, 120] and F(a) == [10, 20, 115, 125], (F(a), F(b)))
    ok("l'entrée n'a pas changé, image pour image", proche(film(a, 0, 40), ea) and proche(film(b, 0, 40), eb))
    ok("la sortie est l'entrée à l'envers, image pour image", proche(film(a, 115, 125), film(a, 10, 20)[::-1]) and proche(film(b, 100, 120), film(b, 15, 35)[::-1]))
    ok("entre les deux, rien ne bouge", proche(film(a, 20, 115), [2] * 96) and proche(film(b, 35, 100), [4] * 66))
    ok("les clés de la sortie sont choisies, pas celles de l'entrée", {round(k.co.x) for _o, _f, k in T.picked_keys_by_layer(C)} == {100, 115, 120, 125})
def sortie_ordre():
    a, b = deux(); prend(a, b); sc.frame_set(100); A.keys_exit(mode="LAYER"); ok("dans l'ordre des arrivées", F(a)[2:] == [100, 110] and F(b)[2:] == [105, 125], (F(a), F(b)))
def sortie_finit():
    a, b = deux(); prend(a, b); sc.frame_set(100); A.keys_exit(mode="ALL", finish_here=True); ok("elle finit à la tête de lecture", F(a)[2:] == [90, 100] and F(b)[2:] == [75, 95], (F(a), F(b)))
def sortie_au_bout():
    a, b = deux(); T.give_span(a, sc); T.set_span(a, 0, 150); prend(a, b); sc.frame_set(12); A.keys_exit(mode="ALL")
    ok("tête de lecture dans l'entrée : elle finit avec le calque le plus court", F(a)[2:] == [140, 150] and F(b)[2:] == [125, 145], (F(a), F(b)))
def sortie_sans_place():
    a, b = deux(); T.give_span(a, sc); T.set_span(a, 0, 40); prend(a, b); sc.frame_set(12); r = A.keys_exit(mode="ALL")
    ok("pas la place : rien ne change", r == {"CANCELLED"} and F(a) == [10, 20] and F(b) == [15, 35], (r, F(a), F(b)))
def sortie_ailleurs():
    a = lay("A"); cles(a, (0, 0), (10, 5), (40, 8)); cles(a, (0, 0), (10, 1), (40, 2), p="scale"); prend(a, si=lambda fc, k: k.co.x < 11); sc.frame_set(100); A.keys_exit(mode="ALL")
    ok("le calque a bougé depuis : elle part de là où il est", V(a) == [0, 5, 8, 8, 3] and V(a, "scale") == [0, 1, 2, 2, 0], (V(a), V(a, "scale")))
def sortie_rebond():
    a = lay("A"); cles(a, (0, 0), (20, 5))
    for fc in T.curves_for(a, "location"):
        for k in fc.keyframe_points: k.interpolation = "ELASTIC"
    e = film(a, 0, 20); prend(a); sc.frame_set(60); A.keys_exit(mode="ALL"); ok("un rebond : rien n'oscille en attendant", proche(film(a, 20, 60), [5] * 41) and proche(film(a, 0, 20), e), film(a, 20, 60)[:6])
def sortie_auto():
    a = lay("A"); cles(a, (0, 0), (20, 5), (30, 4), (50, 9)); T.set_shape([(fc, k) for fc in T.curves_of(a) for k in fc.keyframe_points], "AUTO"); e = film(a, 0, 50); prend(a); sc.frame_set(80); A.keys_exit(mode="ALL")
    ok("poignées automatiques : pareil", proche(film(a, 0, 50), e) and proche(film(a, 80, 130), e[::-1]))
# ---- la cascade
def cinq():
    L = [lay(n) for n in "EDCBA"][::-1]              # le dernier créé est en haut
    for o in L: cles(o, (10, 0), (20, 1))
    prend(*L); return L
def cascade():
    R = {}
    for ordre in ("TOP", "BOTTOM", "CENTER", "EDGES"):
        compo(640, 360); sc.frame_end = 200; L = cinq(); A.keys_cascade(step=4, order=ordre); R[ordre] = [F(o)[0] - 10 for o in L]
    ok("de haut en bas, de bas en haut, du centre, des bords", R == {"TOP": [0, 4, 8, 12, 16], "BOTTOM": [16, 12, 8, 4, 0], "CENTER": [8, 4, 0, 4, 8], "EDGES": [0, 4, 8, 4, 0]}, R)
    ok("les écarts dans le calque restent", F(L[1]) == [14, 24], F(L[1]))
def cascade_courbe():
    D = cles_cascade.decalages
    ok("la courbe serre les départs, sans changer les bouts", D(5, 40, "TOP") == [0, 10, 20, 30, 40] and D(5, 40, "TOP", 50) == [0, 2, 10, 22, 40] and D(5, 40, "TOP", -50) == [0, 20, 28, 35, 40], (D(5, 40, "TOP", 50), D(5, 40, "TOP", -50)))
    ok("au hasard : chacun son tour, et le même tirage redonne le même ordre", sorted(D(9, 80, "RANDOM", 0, 3)) == list(range(0, 81, 10)) and D(9, 80, "RANDOM", 0, 3) == D(9, 80, "RANDOM", 0, 3) != D(9, 80, "RANDOM", 0, 4))
def cascade_proprietes():
    a = lay("A"); cles(a, (10, 0), (20, 1)); cles(a, (10, 1), (20, 2), p="scale"); prend(a); A.keys_cascade(step=5)
    ok("un seul calque : par propriété", {F(a)[0], F(a, "scale")[0]} == {10, 15}, (F(a), F(a, "scale")))
    ok("X, Y et Z ensemble", all(len({round(fc.keyframe_points[0].co.x) for fc in T.curves_for(a, p)}) == 1 for p in ("location", "scale")))
    prend(a, si=lambda fc, k: fc.data_path == "scale"); ok("une seule propriété : rien à étaler", A.keys_cascade(step=5) == {"CANCELLED"})
# ---- coller une partie
def avance(o, p="location"):
    """Où en est le mouvement, de 0 à 1, à dix moments"""
    fc, (a, b) = X(o, p), X(o, p).keyframe_points[:2]; return [(fc.evaluate(a.co.x + (b.co.x - a.co.x) * i / 10) - a.co.y) / (b.co.y - a.co.y) for i in range(11)]
def accelere():
    a, b = lay("A"), lay("B"); cles(a, (10, 1), (20, 2)); adoucit(a); adoucit(a, cote="IN", n=1, v=30); cles(b, (30, 5), (70, -3)); cles(b, (0, 1), (8, 3), p="scale")
    T.set_shape([(fc, k) for fc in T.curves_of(b) for k in fc.keyframe_points], "LINEAR"); m = avance(a)
    prend(a); A.keys_copy(); prend(b); ok("coller", A.keys_paste_part(do="EASE") == {"FINISHED"})
    ok("la même accélération sur un trajet plus long et à l'envers", proche(avance(b), m, 2e-3), [round(x, 3) for x in avance(b)] + [round(x, 3) for x in m])
    ok("et sur une autre propriété", proche(avance(b, "scale"), m, 2e-3))
    ok("ni le temps ni les valeurs ne changent", F(b) == [30, 70] and V(b) == [5, -3] and F(b, "scale") == [0, 8] and V(b, "scale") == [1, 3], (F(b), V(b)))
def une_seule():
    a, b = lay("A"), lay("B"); cles(a, (10, 1), (20, 2)); adoucit(a); cles(b, (0, 0), (10, 1), (20, 0), (30, 1)); T.set_shape([(fc, k) for fc in T.curves_of(b) for k in fc.keyframe_points], "LINEAR")
    prend(a, si=lambda fc, k: k.co.x < 15); A.keys_copy(); prend(b, si=lambda fc, k: abs(k.co.x - 10) < 1); A.keys_paste_part(do="EASE"); K = X(b).keyframe_points
    ok("une clé qui part : seul le départ change", [k.interpolation for k in K][:3] == ["LINEAR", "BEZIER", "LINEAR"] and abs((K[1].handle_right.x - 10) / 10 - .8) < 1e-3, [k.interpolation for k in K])
def maintien():
    a, b = lay("A"), lay("B"); cles(a, (10, 1), (20, 2)); cles(b, (0, 0), (10, 1))
    for fc in T.curves_of(a): fc.keyframe_points[0].interpolation = "CONSTANT"
    prend(a); A.keys_copy(); prend(b); A.keys_paste_part(do="EASE"); ok("un maintien se colle aussi", X(b).evaluate(9) == 0, X(b).evaluate(9))
def colle_valeurs():
    a, b = lay("A"), lay("B"); cles(a, (10, 1), (20, 7)); cles(b, (30, 0), (50, 2)); adoucit(b); cles(b, (0, 1), (9, 2), p="scale"); m = avance(b); prend(a); A.keys_copy(); prend(b); A.keys_paste_part(do="VALUE")
    ok("les valeurs seules : temps et accélération restent", V(b) == [1, 7] and F(b) == [30, 50] and proche(avance(b), m, 2e-3), (V(b), F(b), avance(b), m))
    ok("une autre propriété n'est pas touchée", V(b, "scale") == [1, 2])
    prend(b, si=lambda fc, k: fc.data_path == "scale"); ok("rien de commun : on le dit", A.keys_paste_part(do="VALUE") == {"CANCELLED"})
    T.key_clipboard.clear(); ok("rien de copié : on le dit", A.keys_paste_part(do="EASE") == {"CANCELLED"})
for f in (sortie, sortie_ordre, sortie_finit, sortie_au_bout, sortie_sans_place, sortie_ailleurs, sortie_rebond, sortie_auto, cascade, cascade_courbe, cascade_proprietes, accelere, une_seule, maintien, colle_valeurs): essai(f)
