"""Poser des cases vides, à la souris : le menu de la case, la fenêtre, Entrée, puis on dessine dans la première case avec la pelure des deux poses."""
import os, sys, math; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, cases, rythme as R
D = lambda: O("Dessin")
def op(nom, ctx="EXEC_DEFAULT", **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(ctx, **k)
    return f
def poses():
    o = D(); lay = o.data.layers[0]; [lay.frames.remove(q) for q in [q.frame_number for q in lay.frames]]
    for k, x in ((0, -2.5), (16, 2.5)):
        dr = lay.frames.new(k).drawing; dr.add_strokes([37]); s = dr.strokes[0]; s.material_index = 0
        for i, p in enumerate(s.points): p.position = (x + math.cos(i / 18 * math.pi), math.sin(i / 18 * math.pi), 0); p.radius = .05; p.opacity = 1
        dr.tag_positions_changed()
    anim2d.touch(o); S().frame_set(2); S().ak_onion = True; anim2d.sync()
    with vue(): bpy.ops.ed.undo_push(message="poses")
K = lambda: anim2d.keys(D())
milieu = lambda: (W().width * .5, W().height * .6)
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien, poses, op("tool", tool="SELECT"), rien, rien, lambda: bouge(*milieu()) if "bouge" in globals() else None, rien,
 op("pace", "INVOKE_DEFAULT", n=3, pace="IN"), *[rien] * 5, shot("fenetre"), *[rien] * 4, shot("fenetre"), lambda: touche("RET"), *[rien] * 5,
 lambda: ok("Entrée : trois cases vides, serrées vers l'arrivée", list(K().values()) == ["FULL", "EMPTY", "EMPTY", "EMPTY", "FULL"] and [k for k in K()][1:4] == R.places(3, 16, dict((k, c) for k, _n, c in R.PACE)["IN"]), K()),
 lambda: ok("on est sur la première", S().frame_current == list(K())[1], S().frame_current), shot("poses"), *[rien] * 4, shot("poses"),
 op("tool", tool="BRUSH"), *[rien] * 5, geste(lambda: trait(milieu(), 120)) if "trait" in globals() else rien, *[rien] * 6, shot("dessin"), op("tool", tool="SELECT"), rien, lambda: touche("Z", oskey=True), *[rien] * 4, shot("fin")]
deroule(LL, .1)
