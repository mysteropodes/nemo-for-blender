"""Le lasso à la souris : à main levée et point par point, tirer, tourner, agrandir, copier, effacer, annuler, et la touche L"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from flottante import *
from bl_ext.user_default.nemo_kit import lasso, lasso_main as lm, lasso_traits as lt, lasso_vue as lv, outil_actif, paint, traits_pose as tp
def dessine():
    """Une barre remplie, et un trait dessus, en pixels de la compo"""
    d = dr() or lay().frames.new(S().frame_current).drawing; o = bpy.context.object; home = tp.plane(o, S())[1]
    for P, plein in (([(500, 300), (1400, 300), (1400, 600), (500, 600)], True), ([(500, 300), (1400, 300), (1400, 600), (500, 600)], False), ([(300, 700), (960, 720), (1600, 700)], False)):
        n = len(d.strokes); d.add_strokes([len(P)]); s = d.strokes[n]; d.set_types(type="POLY", indices=[n]); s.cyclic = len(P) == 4; s.material_index = paint.FILL if plein else paint.LINE
        for q, xy in zip(s.points, home(np.array(P, float))): q.position = (*xy, 0); q.radius = .06; q.opacity = 1; q.vertex_color = (.02, .02, .08, 1)
        if plein: s.fill_id = 1; s.fill_color = (.95, .4, .1, 1); s.fill_opacity = 1; s.hide_stroke = True
    d.tag_positions_changed(); anim2d.touch(o); bpy.ops.ed.undo_push(message="Dessin")
outils = lambda: outil_actif.current(bpy.context)
def en(f):
    """Dans la vue"""
    def g_():
        with vue(): return f()
    return g_
T_ = lambda: en(lambda: lm.tenue(bpy.context))()
def poignee(k):
    with vue(): o, p = lm.cible(bpy.context), lm.tenue(bpy.context); a = lv.poignees(lv.ecran(bpy.context, o, p.cadre))[k]
    return vr().x + a[0], vr().y + a[1]
def tire_(k, dx, dy, **m): return geste(lambda: tire(*poignee(k), dx, dy, **m))
def points(P, fin="LEFTMOUSE"):
    def calc():
        Q = [ecr(*q) for q in P]; L = []
        for q in Q: L += [lambda q=q: ev(*q), lambda q=q: ev(*q, "LEFTMOUSE", "PRESS"), lambda q=q: ev(*q, "LEFTMOUSE", "RELEASE"), rien, rien]
        return L + ([lambda: ev(*Q[0]), lambda: ev(*Q[0], "LEFTMOUSE", "PRESS"), lambda: ev(*Q[0], "LEFTMOUSE", "RELEASE")] if fin == "LEFTMOUSE" else [lambda: ev(*Q[-1], fin, "PRESS"), lambda: ev(*Q[-1], fin, "RELEASE")]) + [rien]
    return geste(calc)
nb = lambda: [len(dr().strokes), sum(s.material_index == paint.FILL for s in dr().strokes)]; boite = lambda: (lambda P: (P.min(0).round(), P.max(0).round()))(tp.plane(bpy.context.object, S())[0](T_().cadre)); photo_ = lambda: lt.empreinte(dr())
tour = [(1000 + 260 * math.cos(t), 450 + 330 * math.sin(t)) for t in np.linspace(0, 6.1, 30)]; presque = lambda a, b, t=6: np.abs(np.subtract(a, b)).max() < t
def cle(k, **m):
    def f(): x, y = ecr(960, 790); (commande if m.pop("cmd", False) else clic)(x, y, k, **m)
    return f
Q = [debut, *PAUSE, calque, *PAUSE, dessine, *PAUSE, loin, cle("L"), *PAUSE, dit("L prend le lasso", lambda: outils() == "LASSO", outils), note("a", photo_), trace(tour), *PAUSE, loin, *PAUSE, shot("entoure"),
     dit("entouré à main levée, le dessin reste entier", lambda: T_() is not None and photo_() == M["a"] and nb() == [3, 1], lambda: (nb(), T_())), note("b", boite),
     g((1000, 450), (1100, 560)), *PAUSE, loin, *PAUSE, shot("tire"), dit("tiré : traits et aplat coupés", lambda: nb()[0] >= 6 and nb()[1] >= 2, nb), dit("de 100 et 110 pixels", lambda: presque(np.subtract(boite(), M["b"]), [(100, 110)] * 2), lambda: (M["b"], boite())),
     annule, *PAUSE, dit("Cmd+Z rend le dessin entier, et la prise", lambda: photo_() == M["a"] and T_() is not None and presque(boite(), M["b"], 2), lambda: (nb(), T_() and boite(), M["b"])),
     tire_("TOURNE", 150, -60), *PAUSE, loin, *PAUSE, shot("tourne"), dit("tourné", lambda: abs((lambda c: c[1][1] - c[0][1])(T_().cadre)) > .1, lambda: T_().cadre), annule, *PAUSE,
     tire_((1, -1), 80, -80, shift=True), *PAUSE, dit("agrandi, aux mêmes proportions", lambda: (lambda a, b: abs(a[0] / b[0] - a[1] / b[1]) < .02 and a[0] > b[0] + 20)(np.subtract(*boite()[::-1]), np.subtract(*M["b"][::-1])), lambda: (boite(), M["b"])), annule, *PAUSE,
     note("n", nb), g((1000, 450), (1000, 800), alt=True), *PAUSE, loin, *PAUSE, shot("copie"), dit("Alt : une copie, l'original reste", lambda: nb()[1] == M["n"][1] + 1 and presque(np.subtract(boite(), M["b"]), [(0, 350)] * 2, 12), lambda: (nb(), M["n"], boite())), annule, *PAUSE, dit("annulée d'un coup", lambda: photo_() == M["a"], nb),
     cle("DEL"), *PAUSE, loin, *PAUSE, shot("efface"), dit("Suppr perce le dessin", lambda: T_() is None and nb()[1] >= 1 and photo_() != M["a"], nb), annule, *PAUSE, dit("et Cmd+Z le rend", lambda: photo_() == M["a"], nb),
     cle("ESC"), *PAUSE, dit("Échap lâche", lambda: T_() is None and outils() == "LASSO", outils), points([(420, 240), (700, 240), (700, 660), (420, 660)]), *PAUSE, dit("point par point, fermé sur le premier", lambda: T_() is not None and presque(boite()[1][0], 700, 12), lambda: T_() and boite()),
     loin, *PAUSE, shot("points"), points([(200, 200), (300, 200), (300, 300)], "ESC"), *PAUSE, dit("Échap abandonne le tour en cours", lambda: not lm.ici["geste"], lambda: lm.ici), points([(420, 240), (700, 240), (700, 660), (420, 660)], "RET"), *PAUSE, dit("ou fermé avec Entrée", lambda: T_() is not None),
     note("p", lambda: S().frame_current), cle("RIGHT_ARROW", shift=True), *PAUSE, dit("flèches : dix pixels, sans changer d'image", lambda: presque(boite()[1][0], 710, 12) and S().frame_current == M["p"], lambda: (boite(), S().frame_current)), note("n", nb), cle("D", cmd=True), *PAUSE, dit("Cmd+D double", lambda: nb()[1] == M["n"][1] + 1, lambda: (nb(), M["n"])),
     cle("C", cmd=True), *PAUSE, note("n", nb), cle("V", cmd=True), *PAUSE, dit("Cmd+C, Cmd+V", lambda: nb()[1] == M["n"][1] + 1 and len(S().objects) == 2, lambda: (nb(), M["n"], len(S().objects))),
     lambda: clic(*ecr(960, 800), "RIGHTMOUSE"), *PAUSE, *PAUSE, shot("menu"), lambda: ev(*ecr(960, 800), "ESC", "PRESS"), lambda: ev(*ecr(960, 800), "ESC", "RELEASE"), *PAUSE, cle("ESC"), *PAUSE, trace(tour), *PAUSE, outil("STROKES"), *PAUSE, *PAUSE,
     dit("les morceaux arrivent choisis dans l'outil des traits", lambda: bpy.context.mode == "EDIT_GREASE_PENCIL" and 1 <= sum(s.select for s in dr().strokes) < len(dr().strokes), lambda: (bpy.context.mode, [s.select for s in dr().strokes])), loin, *PAUSE, shot("traits"), outil("SELECT"), *PAUSE, shot("fin")]
deroule(Q)
