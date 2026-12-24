"""Éditeur de graphes dans la timeline : affichage, clés, poignées, boîte, vitesse, liste de gauche."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import graph as g, graph_edit as ge
Q = []; pas = lambda *F: Q.extend(F)
D = "DOPESHEET_EDITOR"
def dope(): return bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW"))
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.12, .13, .2)); bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "Boite"
        for f, x, y, r in ((10, 300, 700, 0), (40, 1200, 300, 90), (80, 1600, 800, 45)):
            S().frame_set(f); o.ak_x, o.ak_y, o.ak_r = x, y, r
            o.keyframe_insert("location", index=0, frame=f); o.keyframe_insert("location", index=1, frame=f); o.keyframe_insert("location", index=2, frame=f); o.keyframe_insert("rotation_euler", index=2, frame=f)
        S().frame_set(25)
F = lambda p, i: next(c for c in T.curves_for(O("Boite"), p) if c.array_index == i)
px = lambda i: [round(units.to_ae(O("Boite"), "location", i, k.co.y)) for k in F("location", i).keyframe_points]
im = lambda p="location", i=0: [round(k.co.x) for k in F(p, i).keyframe_points]
sel = lambda p="location", i=0: [k.select_control_point for k in F(p, i).keyframe_points]
def L():
    with dope(): return g.lines(bpy.context)
def P(nom, f, cote=1):
    """Pixel de la clé posée à l'image f sur une courbe affichée"""
    r = G(D, "WINDOW")
    with dope():
        v = g.View(bpy.context); l = next(l for l in g.lines(bpy.context) if l.name == nom)
        q = next(q for q in g.points(l, S()) if abs(q[0] - f) < .1)
        return r.x + v.X(q[0]), r.y + v.Y(q[2 if cote > 0 else 1])
def H(nom, f, cote):
    r = G(D, "WINDOW")
    with dope():
        v = g.View(bpy.context); l = next(l for l in g.lines(bpy.context) if l.name == nom); p = g.points(l, S())
        h = next(h for h in g.handles(l, S(), p) if abs(p[h[0]][0] - f) < .1 and h[1] == cote)
        return r.x + v.X(h[2]), r.y + v.Y(h[3])
def C(nom, f):
    r = G(D, "WINDOW")
    with dope():
        v = g.View(bpy.context); l = next(l for l in g.lines(bpy.context) if l.name == nom)
        return r.x + v.X(f), r.y + v.Y(l.value(l.parts[0][0].evaluate(f)))
def ppf():
    with dope(): return (T.x_of(G(D, "WINDOW"), 100) - T.x_of(G(D, "WINDOW"), 0)) / 100       # sur 100 images : x_of est arrondi au pixel
def vp():
    with dope(): return g.View(bpy.context).k
def op(nom, **k):
    with dope(): return getattr(bpy.ops.nemo_kit, nom)("EXEC_DEFAULT", True, **k)
def bascule():
    with dope(): bpy.ops.nemo_kit.graph_switch("INVOKE_DEFAULT")
def nues():
    for c in T.all_curves([O("Boite")]):
        for k in c.keyframe_points: k.select_control_point = False
trois = (rien,) * 3
pas(esc, esc, cree, *trois, bascule, *trois, shot("valeur"), lambda: ok("mode graphe allume", S().ak_graph and A(D).type == D and len(L()) == 3, [l.name for l in L()]),
    lambda: op("graph_fit", every=True), rien, rien, shot("adapte"),
    # clic puis glissé d'une clé : +5 images et valeur
    nues, geste(lambda: [lambda: clic(*P("Position X", 40))]), *trois, lambda: ok("clic : une seule cle", sel() == [False, True, False] and sel(i=1) == [False] * 3, (sel(), sel(i=1))), shot("poignees"),
    geste(lambda: tire(*P("Position X", 40), 5 * ppf() + 1, 100 * vp())), *trois, lambda: ok("glisser : temps et valeur", im() == [10, 45, 80] and abs(px(0)[1] - 1300) < 12 and px(1) == [700, 300, 800], (im(), px(0), px(1))),
    lambda: ok("Y suit dans le temps", im(i=1) == [10, 45, 80] and im("rotation_euler", 2) == [10, 40, 80], (im(i=1), im("rotation_euler", 2))),
    lambda: ok("calque a jour", True), lambda: touche("Z", D, oskey=True), *trois, lambda: ok("annuler", im() == [10, 40, 80] and px(0)[1] == 1200, (im(), px(0))), shot("annule"))
def cible():
    R["y"] = F("location", 0).keyframe_points[1].handle_right.y; R["yl"] = F("location", 0).keyframe_points[1].handle_left.y
pas(geste(lambda: [lambda: clic(*P("Position X", 40))]), rien, cible, geste(lambda: tire(*H("Position X", 40, 1), 6 * ppf(), 40)), *trois,
    lambda: ok("poignee tiree, l'autre suit", F("location", 0).keyframe_points[1].handle_right.y > R["y"] + .1 and F("location", 0).keyframe_points[1].handle_left.y < R["yl"] - .05, [tuple(round(q, 2) for q in getattr(F("location", 0).keyframe_points[1], a)) for a in ("handle_left", "co", "handle_right")]), shot("poignee"),
    cible, geste(lambda: tire(*H("Position X", 40, -1), 0, 45, alt=True)), *trois, lambda: ok("Alt : poignees separees", abs(F("location", 0).keyframe_points[1].handle_right.y - R["y"]) < .02 and F("location", 0).keyframe_points[1].handle_left.y > R["yl"] + .1, (R, F("location", 0).keyframe_points[1].handle_left.y)),
    # Cmd+clic : ajouter ; Suppr : toutes les composantes
    geste(lambda: [lambda: clic(*C("Position Y", 60), oskey=True)]), *trois, lambda: ok("Cmd+clic : cle ajoutee", im(i=1) == [10, 40, 60, 80] == im(i=0), (im(), im(i=1))), lambda: touche("DEL", D), *trois, lambda: ok("Suppr sur X et Y", im(i=1) == [10, 40, 80] == im(i=0), (im(), im(i=1))),
    # cadre de sélection et boîte
    nues, geste(lambda: (lambda a, b: tire(a[0] - 12, max(a[1], b[1]) + 13, b[0] - a[0] + 24, -abs(a[1] - b[1]) - 30))(P("Position X", 40), P("Position X", 80))), *trois, lambda: ok("cadre", sel()[1:] == [True, True], (sel(), sel(i=1), sel("rotation_euler", 2))), shot("cadre"))
def vue_ok(n, a, b):
    def f():
        r = G(D, "WINDOW")
        with dope(): x0, x1 = T.x_of(r, a), T.x_of(r, b)
        ok("vue : " + n, abs(x0 - T.px(40)) < 30 and abs(r.width - x1 - T.px(40)) < 30, (x0, x1, r.width))
    return f
def bord(c):
    r = G(D, "WINDOW")
    with dope():
        v = g.View(bpy.context); b = g.box(bpy.context, v, g.lines(bpy.context))
    return {"R": (r.x + b[2], r.y + (b[1] + b[3]) / 2 + 9), "T": (r.x + (b[0] + b[2]) / 2 + 11, r.y + b[3])}[c]
pas(geste(lambda: tire(*bord("R"), 20 * ppf(), 0)), *trois, lambda: ok("boite : etirer le temps", im() == [10, 40, 100], im()), lambda: op("graph_fit", every=True), rien, rien, vue_ok("tout voir", 10, 100), shot("boite"),
    # une seule propriété, depuis la liste
    lambda: col("Boite", tl_places.PROP + 6, "rotation_euler"), *trois, lambda: ok("liste : une propriete", [l.name for l in L()] == ["Rotation"], [l.name for l in L()]), shot("rotation"),
    lambda: col("Boite", tl_places.PROP + 6, "location", shift=True), *trois, lambda: ok("Maj : deux proprietes", len(L()) == 3, [l.name for l in L()]),
    lambda: col("Boite", tl_places.PROP + 6, "location"), *trois, lambda: ok("position seule", len(L()) == 2, [l.name for l in L()]), nues,
    # vitesse
    lambda: setattr(S(), "ak_graph_kind", "SPEED"), *trois, lambda: ok("vitesse : une courbe pour la position", [l.name for l in L()] == ["Position"], [l.name for l in L()]), geste(lambda: [lambda: clic(*P("Position", 40))]), *trois, shot("vitesse"))
def allure(f, c):
    l = L()[0]; return g.speed_at(l, f, c, S())
def direction():
    """Sortie de la clé à l'image : trajectoire séparée, elle est dans la tangente du chemin ; les poignées ne disent plus que l'allure"""
    from bl_ext.user_default.nemo_kit import traj
    a = [F("location", i).keyframe_points[1] for i in (0, 1)]; q = [traj.tangent(k)[1] if traj.on(O("Boite")) else (k.handle_right - k.co).y for k in a]; return math.atan2(q[1], q[0])
pas(lambda: R.update(d=direction(), v=allure(40, 1)), geste(lambda: tire(*H("Position", 40, 1), 5 * ppf(), 40)), *trois, lambda: ok("vitesse : plus vite, meme direction", allure(40, 1) > R["v"] + 20 and abs(direction() - R["d"]) < .02, (R["v"], allure(40, 1), R["d"], direction())), shot("vitesse2"),
    lambda: T.picked_keys and op("graph_fit", every=False), rien, rien, vue_ok("cle choisie au centre", 28, 52), shot("zoom"),
    lambda: touche("F9", D), *trois, lambda: ok("F9 : vitesse nulle", abs(allure(40, 1)) < 5, allure(40, 1)), shot("f9"),
    lambda: setattr(S(), "ak_graph_kind", "VALUE"), lambda: setattr(S(), "ak_graph_auto", True), rien, rien)
def molette(): 
    r = G(D, "WINDOW"); x, y = r.x + r.width // 2, r.y + r.height // 2; ev(x, y); ev(x, y, "WHEELUPMOUSE", "PRESS", oskey=True)
pas(lambda: R.update(k=vp()), molette, *trois, lambda: ok("Cmd+molette : zoom des valeurs", abs(vp() / R["k"] - 1) > .05 and not S().ak_graph_auto, (R["k"], vp())), lambda: setattr(S(), "ak_graph_norm", True), lambda: setattr(S(), "ak_graph_auto", True), lambda: g.picks.clear(), rien, rien, shot("meme_hauteur"), lambda: setattr(S(), "ak_graph_norm", False),
    geste(lambda: [lambda: clic(*P("Position X", 40), t="RIGHTMOUSE")]), *trois, *trois, shot("menu"), esc, rien, bascule, *trois, lambda: ok("retour aux barres", not S().ak_graph), shot("barres"),
    lambda: touche("F3", D, shift=True), *trois, lambda: ok("Maj+F3", S().ak_graph), lambda: op("graph_native"), *trois, lambda: ok("editeur de Blender", any(a.type == "GRAPH_EDITOR" for a in W().screen.areas)))
deroule(Q)
