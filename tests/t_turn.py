"""Dessin au curseur : les dessins défilent avec un réglage, animable, qui tient ou recommence, et se tait pendant qu'on dessine"""
GARDE = "Dessin au curseur"                             # le nom du modificateur, le même dans les deux langues
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import paint, fx, fx_pile, tween as W
C = bpy.context
compo(480, 270); sc.frame_end = 60
o = paint.new_layer(C, "D"); lay = o.data.layers[0]
for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
C.view_layer.objects.active = o; o.select_set(True)
for f, x in ((10, 0), (20, 10), (31, None)):
    dr = lay.frames.new(f).drawing
    if x is not None:
        dr.add_strokes([10])
        for i, p in enumerate(dr.strokes[0].points): p.position = (x, i * .1, 0); p.radius = .03; p.opacity = 1
        dr.tag_positions_changed()
q = W.read(o, 10); q.update(step=1, live=True, curve=(0, 0, 1, 1)); W.compute(o, 10, 20, q)
i = fx.add(C, o, "turn"); ok("le pinceau est lâché", o.mode == "OBJECT"); P = {p[0]: p for p in fx.FX["turn"][3]}
ok("bornes prises sur les dessins, pas sur la case vide", (o[fx.prop(i, "a")], o[fx.prop(i, "b")]) == (10, 20), (o[fx.prop(i, "a")], o[fx.prop(i, "b")]))
def x(f=None):
    if f is not None: sc.frame_set(f)
    C.view_layer.update(); return o.evaluated_get(C.evaluated_depsgraph_get()).modifiers["Dessin au curseur"].offset
def met(v): fx.set_param(o, i, P["pos"], v); return x()
sc.frame_set(3); ok("0, 50, 100 %, au-delà", [met(v) for v in (0, 50, 100, 140, -20)] == [10, 15, 20, 20, 10], [met(v) for v in (0, 50, 100, 140, -20)])
fx.set_param(o, i, P["boucle"], 1.0); ok("en boucle, on recommence", [met(v) for v in (0, 50, 99.9, 100, 150, -10)] == [10, 15, 20, 10, 15, 19], [met(v) for v in (0, 50, 99.9, 100, 150, -10)])
p = fx.path(i, "pos"); o[fx.prop(i, "pos")] = 0.0; o.keyframe_insert(p, frame=0); o[fx.prop(i, "pos")] = 100.0; o.keyframe_insert(p, frame=40)
ok("animé par des clés", len({x(f) for f in range(0, 40)}) == 11, [x(f) for f in range(0, 41, 5)])
# au rendu : le trait se déplace alors que la tête de lecture est hors des dessins
fx.set_param(o, i, P["boucle"], 0.0); o.animation_data.action = None
def large(v):
    met(v); r = rendu(f"tour{v}", 3); return [c for c in range(0, 480, 4) if any(r(c, y)[0] > 60 for y in range(100, 200, 10))]
sc.render.film_transparent = False; o.location.x = 0; A_, B_ = large(0), large(20); ok("le rendu suit le réglage", A_ and B_ and A_ != B_, (A_[:3], B_[:3]))
bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); C.view_layer.update(); from bl_ext.user_default.nemo_kit import fx_turn; fx_turn._watch(sc); m = o.modifiers["Dessin au curseur"]; ok("en dessinant, on voit sa case", not m.show_viewport and m.show_render)
bpy.ops.object.mode_set(mode="OBJECT"); fx_turn._watch(sc); ok("puis le réglage reprend", m.show_viewport)
bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=i); ok("effet retiré, rien ne reste", "Dessin au curseur" not in o.modifiers and not [d for d in (o.animation_data.drivers if o.animation_data else ()) if "Dessin au curseur" in d.data_path])
ok("réservé aux calques dessinés", fx_pile.fits(o, "turn") and not any(fx_pile.fits(q, "turn") for q in sc.objects if q.type != "GREASEPENCIL"))
