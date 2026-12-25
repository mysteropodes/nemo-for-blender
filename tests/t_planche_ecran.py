"""La planche, à la souris : les vignettes du calque, un clic qui pose, Alt pour une copie, Cmd+Z, la planche gardée pour servir un autre calque, le clic droit, un dessin corrigé."""
DIT = {"/Dessin": "/Drawing"}      # ce que l'essai anglais cherche à la place (en.py)
import os, sys, math; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, bucket, comp_layer, couleur, liens, temps_lecture, panes, peek, planche, planche_vue as V, tween
D = lambda n="Dessin": O(n)
fr = lambda n="Dessin": [(c.frames, c.name) for c in planche.cards(D(n))]
def boule(cx, cy, rx, ry, n=36): return [(cx + rx * math.cos(i / n * 2 * math.pi), cy + ry * math.sin(i / n * 2 * math.pi)) for i in range(n + 1)]
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
calme = [rien] * 4 + [quand(lambda: not tween._todo and not V._state["stale"], 6, 60), rien, rien]
va = lambda f: [lambda: S().frame_set(f), rien, rien]
BOUCHES = ([(-.5 + i / 10, -.7 - .25 * math.sin(i / 10 * math.pi)) for i in range(11)], boule(0, -.8, .3, .38), boule(0, -.75, .5, .16), [(-.5 + i / 10, -.75) for i in range(11)], boule(0, -.8, .16, .18))
def poses(nom, cles):
    def f():
        o = D(nom); lay = o.data.layers[0]
        for q in [q.frame_number for q in lay.frames]: lay.frames.remove(q)
        for k, b in cles:
            dr = lay.frames.new(k).drawing
            for P in (boule(0, 0, 1.5, 1.7), boule(-.55, .5, .14, .2, 14), boule(.55, .5, .14, .2, 14), BOUCHES[b]):
                dr.add_strokes([len(P)]); s = dr.strokes[-1]; s.material_index = 0
                for p, q in zip(s.points, P): p.position = (*q, 0); p.radius = .05; p.opacity = 1
            dr.set_types(type="POLY", indices=list(range(4))); dr.tag_positions_changed()
        anim2d.touch(o); S().frame_set(0)
        with vue(): bpy.ops.ed.undo_push(message="poses")
    return f
def place(i, bouton=False):
    """Où est la vignette n° i, à l'écran"""
    r = next(r for a in bpy.context.screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI" and any(q[0].startswith("AK_PT_planche") for q in peek.panels(r)))
    u = 20 * bpy.context.preferences.system.ui_scale; q = next(q for q in peek.panels(r) if q[0].startswith("AK_PT_planche")); y = q[2] + .5 * u; ident = V._state["cards"][i].id
    for h, ids in reversed(V._state["rows"]):
        if ident in ids: return r.x + q[1] + .5 * u + (ids.index(ident) + .5) * (q[3] - q[1] - u) / len(ids), r.y + y + (.5 * u if bouton else u + (h - 1) * u / 2)
        y += h * u
def region(): return next(r for a in bpy.context.screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI" and any(q[0].startswith("AK_PT_planche") for q in peek.panels(r)))
def pose(i, bouton=False, **k): return [amene(lambda: (region(), *place(i, bouton))), rien, rien, geste(lambda: [lambda: clic(*place(i, bouton), **k)]), rien, *calme]
couleurs = lambda: len({V.key(c) for c in V._state["cards"] if V.key(c) in V._pics})
lus = []
def compte():
    vrai = V.read; V.read = lambda c: (lus.append(1), vrai(c))
def choisis(n):
    def f():
        for x in bpy.context.selected_objects: x.select_set(False)
        D(n).select_set(True); bpy.context.view_layer.objects.active = D(n)
    return f
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien, poses("Dessin", [(0, 0), (6, 1), (12, 2), (18, 3), (24, 4)]), op("tool", tool="SELECT"), rien, lambda: panes.show(bpy.context, "Planche", "R"), rien, rien, *calme,
 lambda: ok("cinq vignettes peintes", len(V._state["cards"]) == 5 and couleurs() == 5, (len(V._state["cards"]), couleurs())), lambda: ok("elles sont à l'écran sans rien toucher", V._state["rows"], V._state["rows"]), *[rien] * 6, shot("planche"), *[rien] * 4, shot("planche"),
 *va(30), *pose(1), lambda: ok("un clic sur l'image pose le dessin, lié", fr()[1][0] == [6, 30] and 30 in liens.groups(D()), (fr(), liens.groups(D()))), shot("pose"),
 *va(36), *pose(2, True), lambda: ok("un clic sur le numéro aussi", fr()[2][0] == [12, 36], fr()),
 *va(42), *pose(1, alt=True), lambda: ok("Alt : une copie, sans lien", fr()[1][0] == [6, 30, 42] and 42 not in liens.groups(D()), (fr(), liens.groups(D()))),
 lambda: touche("Z", oskey=True), rien, *calme, *calme, lambda: ok("Cmd+Z l'enlève", fr()[1][0] == [6, 30], fr()),
 *va(18), *pose(0), lambda: ok("le dessin remplacé est mis de côté", [c.aside for c in V._state["cards"]][-1] == 0 and fr()[0][0] == [0, 18], fr()), shot("cote"),
 *va(48), *pose(4), lambda: ok("on le repose : il n'est plus de côté", ([48], "") in fr(), fr()),
 lambda: bpy.ops.nemo_kit.planche(do="NAME", id=V._state["cards"][1].id, name="O"), rien, *calme, lambda: ok("nommé", fr()[1] == ([6, 30], "O"), fr()),
 geste(lambda: [lambda: clic(*place(1), t="RIGHTMOUSE")]), rien, rien, rien, shot("menu"), esc, rien,
 lambda: bpy.ops.nemo_kit.planche(do="PIN"), rien, op("frames", do="LAYER"), rien, rien, lambda: setattr(bpy.context.object, "name", "Autre"), poses("Autre", [(0, 3)]), choisis("Autre"), rien, *calme,
 lambda: ok("la planche gardée montre encore l'autre calque", V._state["of"].endswith("/Dessin") and bpy.context.object == D("Autre"), V._state["of"]), *va(6), *pose(1), lambda: ok("poser sur un autre calque : une copie, avec son nom", fr("Autre") == [([0], ""), ([6], "O")] and fr()[1][0] == [6, 30], (fr("Autre"), fr())), shot("autre"),
 lambda: bpy.ops.nemo_kit.planche(do="PIN"), rien, *calme, lambda: ok("rendue : elle suit le calque choisi", V._state["of"].endswith("/Autre") and len(V._state["cards"]) == 2, V._state["of"]),
 choisis("Dessin"), rien, *va(0), *calme, lambda: globals().update(vu=[c.look for c in V._state["cards"]]), lambda: (setattr(bucket.shown(D().data.layers[0], 0).strokes[3].points[5], "position", (0, -1.4, 0)), anim2d.touch(D())), rien, *calme,
 lambda: ok("un dessin corrigé : sa vignette se refait, elle seule", sum(a != b for a, b in zip(vu, [c.look for c in V._state["cards"]])) == 1 and couleurs() == len(V._state["cards"]), len(vu)), shot("corrige"), *[rien] * 4, shot("corrige"),
 compte, lambda: touche("SPACE"), rien, rien, *[rien] * 10, lambda: ok("la lecture tourne, la planche ne relit rien", bpy.context.screen.is_animation_playing and not lus, len(lus)), lambda: touche("SPACE"), rien, rien,
 lambda: globals().update(b=S()), lambda: bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"), rien, lambda: globals().update(k=comp_layer.place(bpy.context, b, frame=0)), rien, lambda: choisis(k.name)(), rien, *calme, lambda: panes.show(bpy.context, "Planche", "R"), *calme,
 lambda: ok("une compo posée : ses images clés", V._state["of"].endswith("/" + k.name) and len(V._state["cards"]) >= 5, (V._state["of"], [c.frames for c in V._state["cards"]])),
 *va(40), *pose(2), lambda: ok("un clic choisit l'image qu'elle montre, tenue ensuite", [temps_lecture.image(k, f, S()) for f in (39, 40, 60)] == [39, V._state["cards"][2].frames[0], V._state["cards"][2].frames[0]], [temps_lecture.image(k, f, S()) for f in (39, 40, 60)]), *[rien] * 4, shot("compo"), *[rien] * 4, shot("compo")]
deroule(LL, .1)
