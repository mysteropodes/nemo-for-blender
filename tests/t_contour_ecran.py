"""La pelure en contour seul : des lignes fines aux mêmes places que les fantômes de Blender, qui se taisent ; un aplat ne montre que son bord ; le fichier enregistré garde la pelure de Blender."""
import os; exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_pelure.py"), encoding="utf-8").read().split("\nLL = ")[0])
from bl_ext.user_default.nemo_kit import paint, pelure_traits as PT
sk = lambda: [q.use_onion_skinning for q in D().data.layers]
def gros():
    for q in D().data.layers[0].frames:
        if q.frame_number not in PLACE: continue
        for p in q.drawing.strokes[0].points: p.radius = .3
        q.drawing.tag_positions_changed()
    tween.check(D()); anim2d.touch(D())
def large(n, x):
    """Largeur de la tache de couleur autour de x, en unités de la compo"""
    im = bpy.data.images.load(OUT + "/" + n + ".png"); w, h = im.size; P = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(P); P = P.reshape(h, w, 4); bpy.data.images.remove(im); k = w / W().width; y = int(pt(0, .1)[1] * k); a, b = (int(pt(v, 0)[0] * k) for v in (x - 1, x + 1)); L = P[y, a:b]
    return float((abs(L[:, 0] - L[:, 2]) > .12).sum()) / (b - a) * 2
def garde():
    bpy.ops.wm.save_as_mainfile(filepath=OUT + "/contour.blend", copy=True)
    with bpy.data.libraries.load(OUT + "/contour.blend") as (a, b): b.grease_pencils = [D().data.name]
    q = b.grease_pencils[0]; ok("le fichier garde la pelure de Blender", all(l.use_onion_skinning for l in q.layers)); bpy.data.grease_pencils.remove(q); ok("et l'écran reste en contour", not any(sk()), sk())
def rempli():
    o = D(); dr = next(q for q in o.data.layers[0].frames if q.frame_number == 0).drawing; dr.add_strokes([4]); s = dr.strokes[-1]; s.material_index = paint.FILL; s.cyclic = True
    for p, q in zip(s.points, ((-5, -1), (-3, -1), (-3, 1), (-5, 1))): p.position = (*q, 0); p.radius = .05; p.opacity = 1
    dr.tag_positions_changed(); anim2d.touch(o); ok("un aplat sous des traits ne se montre pas", len(PT.lines(o, 0)) == 22, len(PT.lines(o, 0))); dr.remove_strokes(indices=[0]); ok("un dessin d'aplats montre son bord", len(PT.lines(o, 0)) == 8, len(PT.lines(o, 0)))
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien, poser, gros, rien, rien, lambda: S().frame_set(6), *[rien] * 4, shot("plein"), *[rien] * 4, shot("plein"), lambda: ok("avant : des fantômes épais", large("plein", -4) > .4, large("plein", -4)),
 regle(ak_onion_line=True), rien, rien, lambda: ok("les fantômes de Blender se taisent", not any(sk())), *[rien] * 4, shot("fin1"), *[rien] * 4, shot("fin1"), lambda: ok("des lignes fines", .005 < large("fin1", -4) < .1, large("fin1", -4)),
 *voit("aux mêmes places", 12, [-4, -1.5], [3.5]), *voit("sur un intermédiaire", 9, [-4, -1.5], [1, 3.5]), *voit("fin d'un cycle", 18, [-1.5, 1], [-4], ak_onion_loop=True, ak_onion_out=1), regle(ak_onion_loop=False, ak_onion_out=2),
 garde, rien, rien,
 lambda: touche("SPACE"), *[rien] * 6, shot("lecture"), lambda: ok("rien pendant la lecture", bpy.context.screen.is_animation_playing), lambda: touche("SPACE"), *[rien] * 4, lambda: S().frame_set(6), rien, rempli, rien, regle(ak_onion_line=False), rien, rien, lambda: ok("décoché : ceux de Blender reviennent", all(sk())), popover, rien, rien, shot("menu"), esc]
deroule(LL, .1)
