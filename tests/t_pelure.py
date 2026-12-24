"""Poses clés d'abord : la pelure ne montre pas les intermédiaires calculés, J, K, F et Feuilleter ne s'y arrêtent pas, et un cycle montre sa première pose à la fin.
Les fantômes se comptent sur l'image de la fenêtre : un trait vertical par dessin, à une place différente à chaque pose."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, cells, flybar, tween
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
D = lambda: O("Dessin")
PLACE = {0: -4, 6: -1.5, 12: 1, 18: 3.5}
def pt(x, y):
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, a.spaces.active.region_3d, Vector((x, y, 0))); return r.x + q.x, r.y + q.y
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
def poser():
    o = D(); lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for k, x in PLACE.items():
        dr = lay.frames.new(k).drawing; dr.add_strokes([12]); dr.strokes[0].material_index = 0
        for j, p in enumerate(dr.strokes[0].points): p.position = (x, j / 4 - 1.4, 0); p.radius = .05; p.opacity = 1
    for k in (0, 6, 12): tween.write(o, k, {**tween.read(o, k), "step": 1, "live": True, "curve": (0, 0, 1, 1), "sig": 0})
    tween.check(o); o.update_tag(); S().frame_set(6)
def fantomes(n):
    """Où sont les traits rouges et bleus sur l'image de la fenêtre, en unités de la compo"""
    im = bpy.data.images.load(OUT + "/" + n + ".png"); w, h = im.size; P = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(P); P = P.reshape(h, w, 4); bpy.data.images.remove(im)
    k = w / W().width; y = int(pt(0, .1)[1] * k); x0, x1 = (int(pt(x, 0)[0] * k) for x in (-5, 5)); L = P[y, x0:x1]
    def ou(a, b):
        i = np.flatnonzero(L[:, a] > L[:, b] + .12); g = np.split(i, np.flatnonzero(np.diff(i) > 4) + 1) if len(i) else []
        return [round(float(q.mean()) / (x1 - x0) * 10 - 5, 1) for q in g]
    return ou(0, 2), ou(2, 0)
def pres(a, b): return len(a) == len(b) and all(abs(p - q) < .25 for p, q in zip(a, b))
def regle(**k):
    def f():
        for n, v in k.items(): setattr(S(), n, v)
    return f
N = [0]
def voit(nom, f, rouge, bleu, **k):
    N[0] += 1; im = f"p{N[0]:02d}"
    return [lambda: S().frame_set(f), regle(**k), rien, rien, rien, shot(im), lambda: (lambda v: ok(nom, pres(v[0], rouge) and pres(v[1], bleu), (v, rouge, bleu)))(fantomes(im))]
def va(nom, k, de, a): return [lambda: S().frame_set(de), rien, lambda: touche(k), rien, rien, lambda: ok(nom, S().frame_current == a, S().frame_current)]
F_ = lambda v: ev(*pt(0, 0), "F", v)
def feuillette():
    x0, y0, x1, y1 = next(q[:4] for q in flybar._zones[G("VIEW_3D", "WINDOW").as_pointer()] if q[4][0] == "tile" and q[4][1] == "flip"); r = G("VIEW_3D", "WINDOW"); return r.x + (x0 + x1) / 2, r.y + (y0 + y1) / 2
vus = []
def suit(*_a): vus.append(S().frame_current)
def sauve():
    d = D().data; bpy.ops.wm.save_as_mainfile(filepath=OUT + "/pelure.blend", copy=True)
    with bpy.data.libraries.load(OUT + "/pelure.blend") as (a, b): b.grease_pencils = [d.name]
    q = b.grease_pencils[0]; v = q.onion_keyframe_type, q.ghost_before_range, q.ghost_after_range, q.use_onion_loop, q.use_onion_fade; bpy.data.grease_pencils.remove(q)
    ok("le fichier garde les réglages simples de Blender", v == ("ALL", 2, 2, False, True), v); ok("et l'écran retrouve les siens", d.onion_keyframe_type == "KEYFRAME" and d.ghost_before_range > 2, (d.onion_keyframe_type, d.ghost_before_range))
def popover():
    a = A("DOPESHEET_EDITOR"); r = G("DOPESHEET_EDITOR", "HEADER"); ev(r.x + r.width * .72, r.y + 300)
    with bpy.context.temp_override(window=W(), area=a, region=r): bpy.ops.wm.call_panel(name="AK_PT_onion")
B = lambda: cells.onion_ends(bpy.context)
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien, poser, rien, rien,
 lambda: ok("des intermédiaires entre les poses", [k for k, v in anim2d.keys(D()).items() if v == "TWEEN"] == [f for f in range(18) if f % 6]),
 *voit("sur une pose : les deux d'avant et d'après", 12, [-4, -1.5], [3.5]),
 *voit("au début", 0, [], [-1.5, 1]),
 *voit("sur un intermédiaire : les poses qui l'entourent", 9, [-4, -1.5], [1, 3.5]),
 *voit("une seule de chaque côté", 9, [-1.5], [1], ak_onion_in=1, ak_onion_out=1),
 lambda: S().frame_set(9), rien, lambda: ok("les repères de la timeline disent pareil", B() == (6, 12), B()),
 lambda: cells.onion_set(bpy.context, "OUT", 19), rien, lambda: ok("tirer le repère bleu compte les poses", S().ak_onion_out == 2, S().ak_onion_out),
 regle(ak_onion_in=2, ak_onion_out=2),
 *voit("sans l'option : les dessins voisins, comme avant", 9, [-1.08, -.67], [.17, .58], ak_onion_keys=False), regle(ak_onion_keys=True),
 *voit("fin d'un cycle sans l'option", 18, [-1.5, 1], []),
 *voit("fin d'un cycle : la première pose revient", 18, [-1.5, 1], [-4], ak_onion_loop=True, ak_onion_out=1),
 *voit("fin d'un cycle : les deux premières", 18, [1], [-4, -1.5], ak_onion_out=2, ak_onion_in=1),
 *voit("avant-dernière pose : la suivante et la première", 12, [-1.5], [-4, 3.5]),
 *voit("milieu du cycle : rien de plus", 6, [-4], [1, 3.5]), regle(ak_onion_loop=False, ak_onion_in=2),
 *va("K saute les intermédiaires", "K", 6, 12), *va("K depuis un intermédiaire", "K", 8, 12), *va("J saute les intermédiaires", "J", 12, 6), *va("J depuis un intermédiaire : la pose d'où il part", "J", 8, 6),
 lambda: S().frame_set(12), rien, lambda: F_("PRESS"), rien, rien, lambda: ok("F montre la pose d'avant", S().frame_current == 6, S().frame_current), lambda: F_("RELEASE"), rien, lambda: ok("et rend l'image", S().frame_current == 12),
 lambda: S().frame_set(8), rien, lambda: F_("PRESS"), rien, rien, lambda: ok("F sur un intermédiaire", S().frame_current == 6, S().frame_current), lambda: F_("RELEASE"), rien,
 op("tool", tool="BRUSH"), rien, rien, lambda: S().frame_set(6), lambda: ev(*feuillette()), rien, lambda: bpy.app.handlers.frame_change_post.append(suit), lambda: ev(*feuillette(), "LEFTMOUSE", "PRESS"),
 quand(lambda: len(vus) > 7, 1, 60), lambda: ev(*feuillette(), "LEFTMOUSE", "RELEASE"), rien, lambda: bpy.app.handlers.frame_change_post.remove(suit),
 lambda: ok("Feuilleter ne passe que par les poses", set(vus) == {0, 6, 12, 18} and S().frame_current == 6, vus),
 op("tool", tool="SELECT"), rien, lambda: S().frame_set(12), rien, sauve,
 regle(ak_onion_loop=True), rien, lambda: S().frame_set(18), popover, rien, rien, rien, shot("volet")]
deroule(LL, .1)
