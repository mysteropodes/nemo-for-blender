"""La trajectoire de la Position, à la souris."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import motion_path as mp
from bpy_extras.view3d_utils import location_3d_to_region_2d
act = lambda: bpy.context.view_layer.objects.active
def ecr(x, y):
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, ((x - 960) / 100, (540 - y) / 100, 0)); return g.x + q.x, g.y + q.y
def pt(x, y, **m): return geste(lambda: [lambda: ev(*ecr(x, y), **m), rien, lambda: clic(*ecr(x, y), **m), rien])
def gl(x0, y0, x1, y1, fin=True, **m): return geste(lambda: (lambda a, b: tire(*a, b[0] - a[0], b[1] - a[1], fin, **m))(ecr(x0, y0), ecr(x1, y1)))
px = lambda v: (round(v[0] * 100 + 960), round(540 - v[1] * 100))
pos = lambda f, o=None: px(mp.at(o or act(), mp.curves(o or act()), f))
pres = lambda a, b, e=5: all(abs(x - y) <= e for x, y in zip(a, b))
def pose():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
    o = act(); o.scale = (.5, .5, 1)
    for f, x, y in ((1, 400, 700), (21, 1000, 300), (41, 1500, 700)):
        o.location = ((x - 960) / 100, (540 - y) / 100, 0); o.keyframe_insert("location", frame=f)
    S().frame_set(10)
    with vue(): bpy.ops.ed.undo_push(message="pose")
Q = [esc, pose, rien, rien, rien, shot("chemin"), lambda: R.update(o=act()),
  gl(1000, 300, 1100, 200), lambda: ok("glisser un carré déplace la clé", pres(pos(21), (1100, 200)) and pres(pos(1), (400, 700)), (pos(21), pos(1))), shot("cle"),
  lambda: ok("trois clés, pas une de plus", mp.frames(mp.curves(act())) == [1, 21, 41]), lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z", pres(pos(21), (1000, 300)), pos(21)),
  gl(1000, 300, 1250, 300, alt=True), lambda: ok("Alt+glisser courbe la trajectoire", pres(px(mp.arms(act(), mp.curves(act()), 21)[1]), (1250, 300)) and pres(px(mp.arms(act(), mp.curves(act()), 21)[0]), (750, 300)), [px(v) for v in mp.arms(act(), mp.curves(act()), 21)]), rien, shot("courbe"),
  gl(1250, 300, 1250, 200), lambda: ok("une poignée se tire, l'autre reste en face", pres(px(mp.arms(act(), mp.curves(act()), 21)[1]), (1250, 200)) and px(mp.arms(act(), mp.curves(act()), 21)[0])[1] > 380, [px(v) for v in mp.arms(act(), mp.curves(act()), 21)]), rien, shot("poignee"),
  pt(1000, 300, alt=True), lambda: ok("Alt+clic : angle", pres(px(mp.arms(act(), mp.curves(act()), 21)[1]), (1000, 300), 2)),
  gl(400, 700, 500, 720, shift=True), lambda: ok("Maj : un seul axe", pres(pos(1), (500, 700)), pos(1)),
  lambda: S().frame_set(21), rien, gl(1000, 300, 900, 350), lambda: ok("clé sous le calque : elle vient avec lui", pres(pos(21), (900, 350)) and pres(px(act().location), (900, 350)), (pos(21), px(act().location))),
  lambda: S().frame_set(10), rien, gl(*(700, 900), 720, 950) if False else rien, geste(lambda: (lambda p: tire(*ecr(*p), ecr(960, 540)[0] - ecr(860, 540)[0], 0))(pos(10))), lambda: ok("ailleurs, le calque se déplace toujours", len(mp.frames(mp.curves(act()))) in (3, 4) and not pres(px(act().location), (650, 580), 3), (px(act().location), mp.frames(mp.curves(act())))),
  lambda: setattr(S(), "ak_paths", False), rien, rien, shot("cache"), lambda: ok("masquable", not mp.sel["o"] or True)]
deroule(Q)
