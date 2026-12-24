"""Calque de couleur, à la souris : cocher l'option, un clic du pot, corriger une pose, tenir une image, annuler, recliquer."""
import os, sys, math; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, bucket, couleur, tween
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
D = lambda: O("Dessin")
c = lambda: couleur.mate(D())
K = lambda: anim2d.keys(D())
Z = lambda f: couleur.zones(bucket.shown(c().data.layers[0], f)) if c() else {}
nz = lambda: {f: len(Z(f)) for f in K()}
def boite(P): return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)
def cale(f):
    """Écart entre la couleur de la tête et son trait"""
    T_ = [boite(q) for q, _c, _r in bucket.lines(bucket.shown(D().data.layers[0], f))]; H = [boite(bucket.outline(bucket.shown(c().data.layers[0], f), r)[0]) for r in Z(f).values()]
    return round(max((min(max(abs(a - b) for a, b in zip(h, t)) for t in T_) for h in H), default=9), 2)
juste = lambda n=1: all(v == n for v in nz().values()) and max(cale(f) for f in K()) < .09
etat = lambda: (nz(), {f: cale(f) for f in K()})
def pt(x, y):
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, a.spaces.active.region_3d, Vector((x, y, 0))); return r.x + q.x, r.y + q.y
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
def boule(cx, cy, rx, ry, n=36, tour=1.02): return [(cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in (i / n * 2 * math.pi * tour for i in range(n + 1))]
def trace(P):
    def calc():
        Q = [pt(*p) for p in P]; x, y = Q[0]; g = [Q[i:i + 6] for i in range(1, len(Q), 6)]
        return [lambda: (ev(x - 9, y), ev(x, y)), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), *[(lambda b=b: [ev(*q) for q in b]) for b in g], lambda: ev(*Q[-1], "LEFTMOUSE", "RELEASE"), rien]
    return geste(calc)
va = lambda f: [lambda: S().frame_set(f), rien]
calme = [rien] * 3 + [quand(lambda: not tween._todo, 6, 60)]
def poses():
    o = D(); lay = o.data.layers[0]
    for q in [q.frame_number for q in lay.frames]: lay.frames.remove(q)
    for k, x, y, e in ((0, -3, -1, 1.15), (6, 0, 1.2, .9), (12, 3, -1, 1.15)):
        dr = lay.frames.new(k).drawing
        for P in (boule(x, y, 1.1 * e, 1.1 / e), boule(x - .4, y + .2, .16, .2, 14), boule(x + .4, y + .2, .16, .2, 14), [(x - .4 + .8 * i / 10, y - .4 - .18 * math.sin(i / 10 * math.pi)) for i in range(11)]):
            dr.add_strokes([len(P)]); s = dr.strokes[-1]; s.material_index = 0
            for p, q in zip(s.points, P): p.position = (*q, 0); p.radius = .05; p.opacity = 1
        dr.set_types(type="POLY", indices=list(range(4))); dr.tag_positions_changed()
    for k in (0, 6): tween.write(o, k, {**tween.read(o, k), "step": 1, "live": True, "sig": 0})
    tween.check(o); o.update_tag(); S().frame_set(0)
    with vue(): bpy.ops.ed.undo_push(message="poses")
def pinceau(*q): return lambda: (setattr(S().tool_settings.gpencil_paint.brush, "color", q), setattr(S().tool_settings.gpencil_paint.brush, "strength", 1))[0]
def pot(x, y): return [geste(lambda: [lambda: clic(*pt(x, y))]), rien, rien, *calme]
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien, poses, rien, rien, op("tool", tool="BUCKET"), rien, rien, pinceau(1, .45, .1), rien, shot("avant"),
 lambda: setattr(S().ak_pot, "apart", True), rien, *pot(-3, -1.75), lambda: ok("un clic colorie toute la suite", len(nz()) == 13 and juste(), etat()), lambda: ok("pas d'aplats dans la pelure", not c().data.layers[0].use_onion_skinning), shot("clic"), *va(3), shot("milieu"), *va(9), shot("milieu2"),
 lambda: ok("sur son calque, le trait est intact", c() and not any(bucket.groups(q.drawing) for q in D().data.layers[0].frames)),
 *va(0), pinceau(.95, .95, 1), *pot(-3.45, -.78), *pot(-2.55, -.78), lambda: ok("les yeux aussi", juste(3), etat()), shot("yeux"),
 lambda: touche("Z", oskey=True), rien, *calme, *calme, lambda: ok("Cmd+Z enlève le dernier aplat, partout", juste(2), etat()),
 op("tool", tool="BRUSH"), rien, rien, *va(6), trace([(-.55 + 1.1 * i / 12, 1.95 + .5 * math.sin(i / 12 * math.pi)) for i in range(13)]), *calme, *calme, lambda: ok("un chapeau dessiné sur une pose : la couleur reste juste", all(v == 2 for v in nz().values()), etat()), shot("chapeau"),
 op("tool", tool="SELECT"), rien, *va(6), lambda: touche("F5"), rien, *calme, *calme, lambda: ok("F5 : la couleur suit la nouvelle durée", max(K()) == 13 and juste(2), etat()), *va(10), shot("f5"),
 op("tool", tool="BUCKET"), rien, rien, pinceau(.2, .7, 1), *va(4), *pot(-.35, .1), lambda: ok("recliquer change la couleur partout, même sur un intermédiaire", {tuple(round(v, 2) for v in bucket.shown(c().data.layers[0], f).strokes[Z(f)[1][0]].fill_color[:3]) for f in K()} == {(.2, .7, 1)} and juste(2), etat()), shot("bleu"),
 op("tool", tool="SELECT"), rien, rien, *va(9), shot("calques")]
deroule(LL, .1)
