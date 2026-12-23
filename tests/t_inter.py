"""Intermédiaires entre deux dessins qui n'ont ni le même nombre de traits, ni le même ordre ; cadre de sélection d'un dessin."""
import os, sys, math; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d
import numpy as np
act = lambda: bpy.context.view_layer.objects.active
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
rond = lambda cx, cy, r, n=40: [(cx + r * math.cos(t * math.tau / n), cy + r * math.sin(t * math.tau / n)) for t in range(n + 1)]
arc = lambda cx, cy, w, h, n=16: [(cx + w * (t / n * 2 - 1), cy + h * (1 - (t / n * 2 - 1) ** 2)) for t in range(n + 1)]
def dessine(f, P):
    lay = act().data.layers[0]; fr = next((q for q in lay.frames if q.frame_number == f), None) or lay.frames.new(f)
    for pts in P:
        fr.drawing.add_strokes([len(pts)]); s = fr.drawing.strokes[-1]
        for p, (x, y) in zip(s.points, pts): p.position = (x, y, 0); p.radius = .05; p.opacity = 1
def pose():
    if act().mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    lay = act().data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    # tête, œil, œil, bouche ; puis la même qui a glissé, dans un autre ordre, avec un chapeau en plus
    dessine(0, [rond(-4, 0, 2), rond(-4.7, .5, .25), rond(-3.3, .5, .25), arc(-4, -.7, .8, -.4)])
    dessine(8, [arc(3, -.7, .8, .3), rond(3.7, .5, .25), [(1.4, 1.9), (3, 3.6), (4.6, 1.9)], rond(3, 0, 2), rond(2.3, .5, .25)])
    act().update_tag(); S().frame_set(0)
def milieu():
    d = next(q for q in act().data.layers[0].frames if q.frame_number == 4).drawing
    L = [(np.array([p.position[:2] for p in s.points]), max(p.opacity for p in s.points)) for s in d.strokes]
    gros = [q for q, _o in L if np.ptp(q, axis=0).min() > 3]
    ok("la tête reste ronde à mi-chemin", len(gros) == 1 and abs(np.ptp(gros[0], axis=0) - 4).max() < .25 and abs(gros[0].mean(axis=0)[0] + .5) < .5, [np.ptp(q, axis=0).round(2).tolist() for q in gros])
    yeux = [q for q, _o in L if np.ptp(q, axis=0).max() < .7]
    ok("les deux yeux se suivent sans se croiser", len(yeux) == 2 and all(abs(np.ptp(q, axis=0) - .5).max() < .1 for q in yeux) and sorted(round(float(q.mean(axis=0)[0]), 1) for q in yeux) == [-1.2, .2], [q.mean(axis=0).round(2).tolist() for q in yeux])
    plus = [q for q, _o in L if len(q) < 9 and np.ptp(q, axis=0).max() > .7]; ok("le trait en plus se trace, sans fondu", len(L) == 5 and min(o for _q, o in L) > .95 and len(plus) == 1 and .3 < np.linalg.norm(np.diff(plus[0], axis=0), axis=1).sum() / 4.67 < .7, [(len(q), round(float(o), 2)) for q, o in L])
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import cage
def ecr(x, y):
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, (x, y, 0)); return g.x + q.x, g.y + q.y
def gl(a, b, **m): return geste(lambda: (lambda p, q: tire(*p, q[0] - p[0], q[1] - p[1], True, **m))(ecr(*a), ecr(*b)))
def bords():
    r = cage.rect([act()]); return [round(v, 2) for q in (r(-1, -1), r(1, 1)) for v in q[:2]]
pres = lambda a, b, e=.12: all(abs(x - y) <= e for x, y in zip(a, b))
Q = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, pose, lambda: S().frame_set(3), op("frames", do="TWEEN"), rien, lambda: ok("sept intermédiaires", [k for k, v in anim2d.keys(act()).items() if v == "TWEEN"] == list(range(1, 8)), anim2d.keys(act())), milieu,
  *[q for f in (0, 2, 4, 6, 8) for q in (lambda f=f: S().frame_set(f), rien, rien, rien, shot(f"i{f}"))],
  op("mode2d", on=False), lambda: T.pick(bpy.context, [act()]), lambda: S().frame_set(0), op("tool", tool="SELECT"), rien, rien, rien, shot("cadre0"), lambda: S().frame_set(8), rien, rien, rien, shot("cadre8"),
  lambda: bpy.ops.ed.undo_push(message="pose"), lambda: ok("le cadre suit le dessin affiché", pres(bords(), (.95, -2.05, 5.05, 3.65)), bords()), lambda: ok("celui de Blender s'efface", not A("VIEW_3D").spaces.active.show_gizmo_tool),
  gl((4, -1.2), (3, -.2)), lambda: ok("glisser l'intérieur déplace", pres(bords(), (-.05, -1.05, 4.05, 4.65), .3) and abs(bords()[2] - bords()[0] - 4.1) < .02, bords()), lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z", pres(bords(), (.95, -2.05, 5.05, 3.65)), bords()),
  gl((5.05, 3.65), (3, .8)), lambda: ok("un coin redimensionne, l'autre reste", pres(bords()[:2], (.95, -2.05), .02) and bords()[2] < 3.5 and abs((bords()[3] + 2.05) / (bords()[2] - .95) - 5.7 / 4.1) < .02, bords()), rien, shot("coin"), lambda: touche("Z", oskey=True), rien, rien,
  gl((5.05, .8), (3, .8)), lambda: ok("un côté : une seule direction", pres(bords(), (.95, -2.05, 3, 3.65), .3) and abs(bords()[3] - 3.65) < .02 and abs(bords()[0] - .95) < .02, bords()), lambda: touche("Z", oskey=True), rien, rien,
  op("add_layer", kind="RECT"), rien, rien, lambda: ok("sur une forme, le cadre de Blender revient", A("VIEW_3D").spaces.active.show_gizmo_tool and not cage.ours(bpy.context)), rien, shot("forme"),
  geste(lambda: [lambda: ev(*ecr(3, -1.95)), rien, lambda: clic(*ecr(3, -1.95)), rien]), rien, lambda: ok("un simple clic choisit le dessin", act().type == "GREASEPENCIL", act().name)]
deroule(Q, .15)
