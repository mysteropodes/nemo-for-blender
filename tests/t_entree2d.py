"""Entrer en Animation 2D : la tête de lecture reste visible dans la timeline, et la pelure d'oignon est réglée d'office."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, cells
Q, att, TL = [], (rien,) * 5, "DOPESHEET_EDITOR"
def en2d(on):
    def f():
        with vue(): bpy.ops.nemo_kit.mode2d(on=on)
    return f
def visible(f):
    def g():
        r = G(TL, "WINDOW"); x, c = T.x_of(r, S().frame_current), 1 / T.frames_per_pixel(r) / T.ui_scale()
        ok(f"image {f} : la tête de lecture se voit", S().frame_current == f and 5 < x < r.width - 5, (round(x), r.width)); ok(f"image {f} : cases d'environ 20 px", 14 < c < 27, round(c, 1))
    return g
def duree(a, b): return lambda: (setattr(S(), "frame_start", a), setattr(S(), "frame_end", b))
for (a, b), L in (((0, 249), (0, 30, 46, 60, 180, 249)), ((1001, 1100), (1001, 1040, 1100))):
    Q += [duree(a, b)]
    for f in L:
        Q += [lambda f=f: S().frame_set(f), *att, en2d(True), *att, visible(f), *([shot(f"tete{f}")] if f in (180, 1040) else []), en2d(False), *att]
def dessins():
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
    o = bpy.context.object
    if o.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for n, f in enumerate((0, 10, 20, 30, 40)):
        fr = lay.frames.new(f); fr.drawing.add_strokes([14]); s = fr.drawing.strokes[-1]
        for j, p in enumerate(s.points): p.position = (-3 + 6 * j / 13, n - 2, 0); p.radius = .08; p.opacity = 1
    o.update_tag(); S().frame_set(24)
def pelure():
    s, o = S(), bpy.context.object; g = o.data
    v = s.ak_onion, s.ak_onion_by, s.ak_onion_in, s.ak_onion_out, round(s.ak_onion_opacity, 2)
    ok("pelure d'oignon : allumée, comptée en dessins, deux avant et deux après, à moitié opaque", v == (True, "DRAWING", 2, 2, .5), v)
    ok("transmise au calque", (g.onion_mode, g.ghost_before_range, g.ghost_after_range) == ("RELATIVE", 2, 2), (g.onion_mode, g.ghost_before_range, g.ghost_after_range))
    ok("visible dans la vue", A("VIEW_3D").spaces.active.overlay.use_gpencil_onion_skin)
    ok("les repères de la timeline entourent les deux dessins d'avant et d'après", tuple(cells.onion_ends(bpy.context)) == (0, 40), cells.onion_ends(bpy.context))
Q += [duree(0, 249), lambda: S().frame_set(0), en2d(True), *att, dessins, *att, pelure, shot("pelure")]
deroule(Q, .06)
