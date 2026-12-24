"""Dessins liés, à la souris : choisir des cases en glissant, répéter, faire l'aller-retour, corriger un tour au pinceau, annuler, rendre indépendant."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, cases, liens, tween
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
D = lambda: O("Dessin")
K = lambda: [f for f, v in anim2d.keys(D()).items() if v == "FULL"]
fr = lambda f: next(q for q in D().data.layers[0].frames if q.frame_number == f).drawing
n = lambda f: len(fr(f).strokes)
G_ = lambda f: liens.groups(D()).get(f)
def pt(x, y):
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, a.spaces.active.region_3d, Vector((x, y, 0))); return r.x + q.x, r.y + q.y
def op(nom, **k):
    def f():
        with vue():
            getattr(bpy.ops.nemo_kit, nom)(**k)
            if nom == "frames": bpy.ops.ed.undo_push(message=nom)      # un script n'inscrit pas d'étape d'annulation, un vrai clic oui
    return f
def poser(*P, pas=0):
    def f():
        o = D(); lay = o.data.layers[0]
        if o.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
        for q in [q.frame_number for q in lay.frames]: lay.frames.remove(q)
        liens.note(o.data, {k: None for k in liens.notes(o.data)})
        for i, k in enumerate(P):
            dr = lay.frames.new(k).drawing; dr.add_strokes([14]); dr.strokes[0].material_index = 0
            for j, p in enumerate(dr.strokes[0].points): p.position = (i * 2 - 3 + j / 26, j / 5 - 1.2, 0); p.radius = .06; p.opacity = 1
        for k in P[:-1] if pas else (): tween.write(o, k, {**tween.read(o, k), "step": pas, "live": True, "sig": 0})
        tween.check(o); cases.span = None; o.update_tag(); S().frame_set(0)
        with vue(): bpy.ops.ed.undo_push(message="poses")
    return f
def xy(f, frac=.5):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "WINDOW")
    with bpy.context.temp_override(window=W(), area=a, region=r): q = next(z for z in T.rows(bpy.context, r)[0] if z[1].name == "Dessin"); return r.x + T.x_of(r, f + frac), r.y + (q[2] + q[3]) / 2
def choisit(a, b): return [geste(lambda: (lambda p, q: tire(p[0], p[1], q[0] - p[0]))(xy(a, .35), xy(b, .35))), rien]
def trait(x, y=0): return geste(lambda: (lambda p, q: tire(p[0], p[1], q[0] - p[0], q[1] - p[1]))(pt(x, y), pt(x + 1.2, y - .8)))
calme = [rien] * 3 + [quand(lambda: not tween._todo, 6, 40)]
va = lambda f: [lambda: S().frame_set(f), rien]
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien, op("tool", tool="SELECT"), rien,
 poser(0, 2, 4), rien, rien, *choisit(0, 5), lambda: ok("cases choisies en glissant", cases.span and cases.span[1:] == (0, 5), cases.span),
 op("frames", do="REPEAT", n=2), rien, *calme, lambda: ok("répéter : liés", K() == [0, 2, 4, 6, 8, 10, 12, 14, 16] and G_(2) == [2, 8, 14], (K(), G_(2))), *va(8), shot("repete"),
 op("tool", tool="BRUSH"), rien, rien, *va(8), trait(-2.5, 1.5), rien, *calme, lambda: ok("un coup de pinceau sur le deuxième tour va dans les trois", [n(f) for f in (2, 8, 14)] == [2, 2, 2] and n(0) == 1, [n(f) for f in K()]), shot("corrige"),
 lambda: touche("Z", oskey=True), rien, *calme, lambda: ok("Cmd+Z l'enlève des trois, et les liens restent", [n(f) for f in (2, 8, 14)] == [1, 1, 1] and G_(2) == [2, 8, 14], ([n(f) for f in K()], G_(2))),
 op("tool", tool="SELECT"), rien, *va(8), lambda: setattr(cases, "span", None), op("frames", do="FREE"), rien, *calme, lambda: ok("Rendre indépendant : seulement cette case", G_(8) is None and G_(2) == [2, 14], G_(2)),
 op("tool", tool="BRUSH"), rien, rien, *va(8), trait(-2.5, 1.5), rien, *calme, lambda: ok("son trait ne va plus ailleurs", [n(f) for f in (2, 8, 14)] == [1, 2, 1], [n(f) for f in (2, 8, 14)]),
 poser(0, 6, 12, pas=1), op("tool", tool="SELECT"), rien, rien, *choisit(0, 12), op("frames", do="PINGPONG"), rien, *calme, lambda: ok("aller-retour avec intervalles", K() == [0, 6, 12, 18, 24] and G_(3) == [3, 21], (K(), G_(3))), *va(18), shot("aller_retour"),
 op("tool", tool="BRUSH"), rien, rien, *va(21), trait(-3, 1.6), rien, *calme, quand(lambda: 21 in K(), 1, 40), rien, *calme, lambda: ok("dessiner sur un intermédiaire du retour : une pose à l'aller aussi", {3, 21} <= set(K()) and G_(3) == [3, 21] and n(3) == n(21) == 2, (K(), G_(3))), shot("intermediaire"),
 lambda: touche("Z", oskey=True), rien, *calme, *calme, lambda: ok("Cmd+Z rend les intermédiaires", K() == [0, 6, 12, 18, 24] and G_(3) == [3, 21] and n(3) == 1, (K(), G_(3), n(3))),
 op("tool", tool="SELECT"), rien, *va(18), lambda: touche("F5"), rien, *calme, *calme, lambda: ok("F5 au retour : ce bout se sépare, tout reste calculé", all(f in anim2d.keys(D()) for f in range(26)) and G_(3) is None and G_(9) == [9, 15], (K(), G_(3), G_(9))),
 poser(0, 2, 4), rien, *choisit(0, 5), op("frames", do="REPEAT", n=1), rien, *va(6), geste(lambda: [lambda: clic(*xy(8), "RIGHTMOUSE")]), rien, rien, rien, shot("menu"), esc]
deroule(LL, .1)
