"""Parent dans le temps : Alt montre les points, tirer pour lier, suivre, délier, refuser une boucle, annuler, enregistrer."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import folders, tlinks, gestures
Q = []; pas = lambda *F: Q.extend(F)
P = lambda n: T.span_of(O(n), S())
def X(f): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + T.x_of(r, f)
Y = lambda n: ligne(n)[1]
def bord(n, k): a, b = P(n); return X({"in": a, "out": b + 1, "whole": (a + b + 1) / 2}[k])
def cles(n): return sorted(round(k.co.x) for f in T.curves_for(O(n), "location")[:1] for k in f.keyframe_points)
def choisir(*n):
    with vue(): T.pick(bpy.context, [O(k) for k in n])
def cree():
    with vue():
        for k in ("TEXT", "ELLIPSE", "RECT"): bpy.ops.nemo_kit.add_layer(kind=k)
    remet()
def remet():
    for n, a, b in (("Rectangle", 10, 50), ("Ellipse", 40, 90), ("Texte", 70, 130)):
        o = O(n); tlinks.unlink(o); T.give_span(o, S()); T.set_span(o, a, b)
        if o.animation_data: o.animation_data_clear()
        for f, x in ((a + 5, 300), (a + 15, 900)): o.location.x = x / 100; o.keyframe_insert("location", frame=f)
        T.show(o, set())
    for fc in T.all_curves([O(n) for n in ("Rectangle", "Ellipse", "Texte")]):
        for k in fc.keyframe_points: k.select_control_point = False
    choisir()
def lie(a, ka, b, kb, **q): return tire(bord(a, ka), Y(a), bord(b, kb) - bord(a, ka), Y(b) - Y(a), alt=True, **q)
def bouge(n, f, d, **m): return tire(X(f), Y(n), X(d) - X(0), **m)
pas(esc, esc, cree, rien, rien)
pas(lambda: ev(X(60), Y("Ellipse")), lambda: ev(X(60), Y("Ellipse"), "LEFT_ALT", "PRESS", alt=True), rien, lambda: ok("Alt montre les points", tlinks.alt), lambda: ev(X(61), Y("Ellipse"), alt=True), shot("liens_alt"), lambda: ev(X(60), Y("Ellipse"), "LEFT_ALT", "RELEASE"), rien, lambda: ok("relacher les cache", not tlinks.alt))
# début suit la fin
pas(geste(lambda: lie("Ellipse", "in", "Rectangle", "out", fin=False) + [shot("liens_trace"), lambda: ev(bord("Rectangle", "out"), Y("Rectangle"), "LEFTMOUSE", "RELEASE", alt=True), rien, rien]),
    lambda: ok("le debut suit la fin d'un autre", O("Ellipse").ak_tl_in.obj == O("Rectangle") and O("Ellipse").ak_tl_in.edge == "out" and P("Ellipse") == (40, 90), (O("Ellipse").ak_tl_in.edge, P("Ellipse"))), lambda: ev(X(60), Y("Texte") - 30), rien, shot("liens_points"))
pas(geste(lambda: tire(bord("Rectangle", "out") - 2, Y("Rectangle"), X(12) - X(0))), rien, lambda: ok("rogner la fin entraine le debut lie", P("Rectangle") == (10, 62) and P("Ellipse") == (52, 90), (P("Rectangle"), P("Ellipse"))), lambda: ok("sans toucher aux cles", cles("Ellipse") == [45, 55], cles("Ellipse")))
pas(lambda: touche("Z", "DOPESHEET_EDITOR", oskey=True), rien, rien, rien, rien, lambda: ok("Cmd+Z rend les deux", P("Rectangle") == (10, 50) and P("Ellipse") == (40, 90), (P("Rectangle"), P("Ellipse"))))
pas(geste(lambda: bouge("Rectangle", 30, 5, fin=False) + [lambda: R.update(v=P("Ellipse")), lambda: touche("ESC", "DOPESHEET_EDITOR"), rien, rien]), lambda: ok("suit pendant le geste, Echap remet tout", R["v"] == (45, 90) and P("Ellipse") == (40, 90) and P("Rectangle") == (10, 50), (R["v"], P("Ellipse"), P("Rectangle"))), lambda: ev(5, 5, "LEFTMOUSE", "RELEASE"))
# le lié bougé à la main garde son nouvel écart
pas(geste(lambda: bouge("Ellipse", 65, 10)), rien, rien, rien, lambda: ok("le calque lie se deplace encore a la main", P("Ellipse") == (50, 100), P("Ellipse")), geste(lambda: bouge("Rectangle", 30, 4)), rien, rien, lambda: ok("et garde son nouvel ecart", P("Ellipse") == (54, 100), P("Ellipse")))
# borne
pas(geste(lambda: bouge("Rectangle", 30, 60)), rien, rien, lambda: ok("un debut ne depasse pas sa fin", P("Ellipse")[0] <= P("Ellipse")[1], P("Ellipse")), rien, rien, rien, geste(lambda: bouge("Rectangle", 90, -60)), rien, rien, lambda: ok("puis il reprend sa place", P("Ellipse") == (54, 100), P("Ellipse")), remet, rien)
# tout le calque
pas(geste(lambda: lie("Texte", "whole", "Ellipse", "whole")), rien, geste(lambda: bouge("Ellipse", 72, -8)), rien, rien, lambda: ok("tout le calque suit, avec ses cles", P("Texte") == (62, 122) and cles("Texte") == [67, 77], (P("Texte"), cles("Texte"))))
pas(geste(lambda: lie("Ellipse", "whole", "Rectangle", "whole")), rien, geste(lambda: bouge("Rectangle", 20, 6)), rien, rien, lambda: ok("en chaine", P("Ellipse") == (38, 88) and P("Texte") == (68, 128) and cles("Texte") == [73, 83], (P("Ellipse"), P("Texte"), cles("Texte"))))
pas(geste(lambda: lie("Rectangle", "in", "Texte", "in")), rien, lambda: ok("boucle refusee", not O("Rectangle").ak_tl_in.obj and P("Rectangle") == (16, 56), P("Rectangle")))
pas(lambda: choisir("Rectangle", "Ellipse", "Texte"), rien, geste(lambda: bouge("Texte", 90, 3)), rien, rien, rien, lambda: ok("tous choisis : personne n'avance deux fois", [P(n)[0] for n in ("Rectangle", "Ellipse", "Texte")] == [19, 41, 71] and cles("Texte") == [76, 86], ([P(n) for n in ("Rectangle", "Ellipse", "Texte")], cles("Texte"))))
pas(lambda: choisir("Rectangle", "Texte"), rien, geste(lambda: bouge("Rectangle", 27, 2)), rien, rien, rien, lambda: ok("le premier et le dernier de la chaine", [P(n)[0] for n in ("Rectangle", "Ellipse", "Texte")] == [21, 43, 73], [P(n) for n in ("Rectangle", "Ellipse", "Texte")]))
# commandes de la timeline : [ amène l'entrée ici
def crochet():
    choisir("Rectangle"); S().frame_set(31)
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.nemo_kit.layer_edge(mode="MOVE_IN")
pas(crochet, rien, rien, rien, rien, rien, lambda: ok("touche [ : les lies suivent aussi", P("Rectangle")[0] == 31 and P("Texte")[0] == 83, (P("Rectangle"), P("Texte"))))
def glisse_temps(): S().frame_set(35); gestures.time_offset(bpy.context, 35, 10)
pas(glisse_temps, rien, rien, rien, rien, lambda: ok("TimeOffset ne decale qu'une fois", P("Rectangle") == (31, 81) and P("Ellipse")[0] == 63 and P("Texte")[0] == 93, [P(n) for n in ("Rectangle", "Ellipse", "Texte")]))
# délier
pas(lambda: choisir(), lambda: clic(bord("Texte", "whole"), Y("Texte"), "RIGHTMOUSE"), rien, rien, lambda: ok("clic droit sur le point : delie", not O("Texte").ak_tl_in.obj and O("Ellipse").ak_tl_in.obj), shot("liens_delie"))
# début ET fin, plusieurs calques, dossier
pas(remet, rien, geste(lambda: lie("Ellipse", "in", "Rectangle", "in")), geste(lambda: lie("Ellipse", "out", "Texte", "out")), rien, geste(lambda: bouge("Rectangle", 30, 6)), geste(lambda: bouge("Texte", 115, 9)), rien, rien, lambda: ok("debut et fin suivent deux calques", P("Ellipse") == (46, 99), P("Ellipse")))
pas(remet, rien, lambda: choisir("Ellipse", "Texte"), geste(lambda: lie("Ellipse", "whole", "Rectangle", "whole")), rien, lambda: ok("plusieurs choisis : tous lies", O("Texte").ak_tl_in.obj == O("Ellipse").ak_tl_in.obj == O("Rectangle")))
def dossier():
    remet(); choisir("Rectangle", "Ellipse")
    with vue():
        bpy.ops.nemo_kit.folder(do="NEW"); choisir("Texte"); R["l"] = bpy.ops.nemo_kit.time_link(mode="in", src="Dossier 1", folder=True)
        T.set_span(O("Ellipse"), 40, 90)
def dossier2(): T.set_span(O("Rectangle"), 3, 50)
pas(dossier, rien, lambda: ok("suivre un dossier entier", O("Texte").ak_tl_in.coll is not None and P("Texte") == (70, 130), P("Texte")), dossier2, rien, rien, rien, rien, rien, lambda: ok("le debut du dossier bouge : le calque suit", P("Texte") == (63, 130), P("Texte")), shot("liens_dossier"))
def boucle():
    choisir("Rectangle")
    with vue(): R["l"] = bpy.ops.nemo_kit.time_link(mode="whole", src="Texte")
pas(boucle, lambda: ok("boucle par un dossier refusee", R["l"] == {"CANCELLED"} and not O("Rectangle").ak_tl_in.obj, R["l"]))
# menu, copie, enregistrement, suppression
def menu(): choisir("Texte"); x, y = ligne("Texte"); clic(x + T.px(tl_places.NAME + 20), y, "RIGHTMOUSE")
def sous(n):
    def f():
        with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.wm.call_menu(name=n)
    return f
pas(menu, rien, rien, shot("liens_menu"), esc, rien, sous("AK_MT_time"), rien, rien, shot("liens_menu2"), esc, rien, sous("AK_MT_time_in"), rien, rien, shot("liens_menu3"), esc, rien)
def relit(): p = OUT + "/liens.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False); bpy.ops.wm.open_mainfile(filepath=p, load_ui=True)
pas(relit, rien, rien, rien, lambda: T.set_span(O("Rectangle"), 8, 50), rien, rien, rien, rien, rien, lambda: ok("enregistre, relu, suit encore", P("Texte") == (68, 130), P("Texte")))
def efface(): [bpy.data.objects.remove(O(n), do_unlink=True) for n in ("Rectangle", "Ellipse")]
pas(efface, rien, rien, rien, rien, lambda: ok("calques suivis effaces : rien ne casse", P("Texte") == (68, 130), P("Texte")), lambda: ok("dessin sans erreur", not skin._error, skin._error))
deroule(Q, .12)
