"""Le trait qui tremble, à la souris : un clic dans le volet, la pelure reste nette, le trait se tait pendant qu'on dessine, il vit pendant la lecture."""
GARDE = "Trait qui tremble"                             # le nom du modificateur, le même dans les deux langues
import os, sys, math; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, bucket, couleur, panes, tremble as TR
D = lambda: O("Dessin")
def boule(cx, cy, rx, ry, n=36): return [(cx + rx * math.cos(i / n * 2 * math.pi), cy + ry * math.sin(i / n * 2 * math.pi)) for i in range(n + 1)]
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
def poses():
    o = D(); lay = o.data.layers[0]; [lay.frames.remove(q) for q in [q.frame_number for q in lay.frames]]
    for k, x in ((0, -1.5), (8, 1.5)):
        dr = lay.frames.new(k).drawing
        for P in (boule(x, 0, 1.5, 1.7), boule(x - .55, .5, .14, .2, 14), boule(x + .55, .5, .14, .2, 14), [(x - .5 + i / 10, -.7 - .25 * math.sin(i / 10 * math.pi)) for i in range(11)]):
            dr.add_strokes([len(P)]); s = dr.strokes[-1]; s.material_index = 0
            for p, q in zip(s.points, P): p.position = (*q, 0); p.radius = .05; p.opacity = 1
        dr.set_types(type="POLY", indices=list(range(4))); dr.tag_positions_changed()
    anim2d.touch(o); S().frame_set(0); S().ak_pot.apart = True; S().tool_settings.gpencil_paint.brush.color = (1, .45, .1); bucket.pour(bpy.context, o, (-1.5, 1)); S().ak_onion = True; anim2d.sync()
    with vue(): bpy.ops.ed.undo_push(message="poses")
m = lambda o: o.modifiers.get("Trait qui tremble")
from bl_ext.user_default.nemo_kit import peek
def bouton(i): return volet(i)[1:]
def volet(i):
    r = next(r for a in bpy.context.screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI" and any(q[0].startswith("AK_PT_tremble") for q in peek.panels(r))); q = next(q for q in peek.panels(r) if q[0].startswith("AK_PT_tremble")); u = 20 * bpy.context.preferences.system.ui_scale
    return r, r.x + q[1] + (i + .5) / 3 * (q[3] - q[1]), r.y + (q[4] - 1.9 * u if not q[6] else q[4] - .6 * u)
def lieu(q, i):
    def f():
        a = A("NLA_EDITOR"); L = [a for a in W().screen.areas if a.type == "NLA_EDITOR"]
        for a in L:
            for r in a.regions:
                if r.type == "UI": print("DIAG", q, "fenêtre", W().width, W().height, "zone", (a.x, a.y, a.width, a.height), "région", (r.x, r.y, r.width, r.height), r.active_panel_category, "volets", [(x[0], *map(round, x[1:6]), x[6]) for x in peek.panels(r)], flush=True)
        print("DIAG", q, "je vise", bouton(i), "échelle", bpy.context.preferences.system.ui_scale, flush=True)
    return f
def vise(q, i): return [lieu(q, i), amene(lambda: volet(i)), rien, lieu(q + " amené", i), geste(lambda: [lambda: ev(*bouton(i))]), rien, lambda: print("DIAG", q, "sous la souris", [dessous("NLA_EDITOR")], flush=True)]
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien, poses, op("tool", tool="SELECT"), rien, lambda: panes.show(bpy.context, "Propriétés", "R"), rien, rien, rien,
 *vise("fermé", 0), geste(lambda: presse(*bouton(0))), rien, rien, rien, *vise("ouvert", 1), shot("ouvert"), geste(lambda: presse(*bouton(1))), rien, rien, rien, *vise("cliqué", 1), quand(lambda: TR.on(D()) and m(D()) and m(couleur.mate(D())), 1, 60), lambda: ok("un clic sur « Vivant » : le trait et sa couleur", TR.on(D()) and m(D()) and m(couleur.mate(D())), [x.name for x in D().modifiers]),
 lambda: ok("il se voit tout de suite", m(D()).show_viewport and m(couleur.mate(D())).show_viewport), *[rien] * 3, shot("vivant"), lambda: S().frame_set(3), *[rien] * 4, shot("vivant3"), *[rien] * 4, shot("vivant3"),
 op("tool", tool="BRUSH"), *[rien] * 5, lambda: ok("pinceau en main : le trait reste à sa place, la couleur aussi", D().mode != "OBJECT" and not m(D()).show_viewport and not m(couleur.mate(D())).show_viewport, D().mode), shot("dessine"),
 lambda: touche("SPACE"), *[rien] * 8, lambda: ok("pendant la lecture, il vit", bpy.context.screen.is_animation_playing and m(D()).show_viewport), lambda: touche("SPACE"), *[rien] * 5, lambda: ok("puis se tait", not m(D()).show_viewport),
 op("tool", tool="SELECT"), *[rien] * 4, lambda: touche("Z", oskey=True), *[rien] * 4, shot("fin")]
deroule(LL, .1)
