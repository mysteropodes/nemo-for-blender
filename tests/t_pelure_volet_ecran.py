"""Les barres de la pelure tirées à la souris, et ce qu'on voit dans la compo : chaque voisin à la hauteur de sa barre, derrière le dessin du moment."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, pelure_volet as volet, viewer
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
D = lambda: O("Dessin")
PLACE = {0: -4, 6: -1.5, 12: 1, 18: 3.5}
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
def pt(x, y):
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, a.spaces.active.region_3d, Vector((x, y, 0))); return r.x + q.x, r.y + q.y
def poser():
    """À chaque pose, un trait debout et un long trait couché qui passe derrière les autres : ils se croisent"""
    o = D(); lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for k, x in PLACE.items():
        dr = lay.frames.new(k).drawing; dr.add_strokes([12, 12])
        for t, P in zip(dr.strokes, ([(x, j / 4 - 1.4) for j in range(12)], [(x - .8 + j * .16, 0) for j in range(12)])):
            t.material_index = 0
            for q, p in zip(t.points, P): q.position = (*p, 0); q.radius = .12; q.opacity = 1
    o.update_tag(); S().frame_set(12)
IM = {}
def lit(n):
    im = bpy.data.images.load(OUT + "/" + n + ".png"); w, h = im.size; P = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(P); bpy.data.images.remove(im); IM[n] = P.reshape(h, w, 4), w / W().width
def pix(n, x, y):
    P, k = IM[n]; a, b = pt(x, y); a, b = int(a * k), int(b * k); return P[b - 2:b + 3, a - 2:a + 3, :3].mean((0, 1))
force = lambda n, x, y=1: float(abs(pix(n, x, y) - pix(n, x + .5, y)).max())
def region(): return next(r for a in W().screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI" and volet.barres.zones.get(r.as_pointer()))
def ou(cle, v=.5, quoi="BAR"):
    """Le point de la fenêtre à la hauteur v de cette barre"""
    r = region(); F = volet.barres.frame(r); z = next(z for z in volet.barres.zones[r.as_pointer()] if z[4:6] == (quoi, cle)); y = F[1] + v * (F[3] - F[1]) if quoi == "BAR" else (z[1] + z[3]) / 2
    return r.x + (z[0] + z[2]) / 2, r.y + y
def tire(*pts, **m):
    """Appuyer sur la première barre, passer par les autres, lâcher"""
    L = [lambda: ev(*ou(*pts[0]), **m), lambda: ev(*ou(*pts[0]), "LEFTMOUSE", "PRESS", **m)]
    L += [lambda p=p: ev(*ou(*p), **m) for p in pts]
    return L + [lambda: ev(*ou(*pts[-1]), "LEFTMOUSE", "RELEASE", **m), rien, rien]
V = lambda c, i: round(volet.value(S(), c, i), 2)
env = lambda a, b, t=.03: abs(a - b) <= t
def regle(**k):
    def f():
        for n, v in k.items(): setattr(S(), n, v)
    return f
def vu(n): return [rien, rien, rien, shot(n), lambda: lit(n)]
def cible():
    a = [round(force("tire", PLACE[k]), 2) for k in (0, 6, 18)]; ok("trois voisins, trois forces, dans l'ordre des barres", a[0] > a[1] + .1 > a[2] + .1 and a[2] > .02, a)
def dessous_dessus():
    c, seul = pix("tire", PLACE[12], 1), pix("rien", PLACE[12], 1); ok("le dessin du moment n'est pas teinté", abs(c - seul).max() < .02, (c, seul))
    a, b = pix("tire", PLACE[0], 0), pix("tire", PLACE[0], 1); ok("deux traits qui se croisent ne foncent pas", abs(a - b).max() < .03, (a, b))
def sauve():
    """Un Blender sans le kit n'a qu'une opacité : il montre sa propre pelure, avec le même nombre de dessins"""
    d = D().data; bpy.ops.wm.save_as_mainfile(filepath=OUT + "/barres.blend", copy=True)
    with bpy.data.libraries.load(OUT + "/barres.blend") as (a, b): b.grease_pencils = [d.name]
    q = b.grease_pencils[0]; v = q.layers[0].use_onion_skinning, q.ghost_before_range, q.ghost_after_range; bpy.data.grease_pencils.remove(q)
    ok("le fichier garde une pelure pour un Blender sans le kit", v == (True, S().ak_onion_in, S().ak_onion_out), (v, S().ak_onion_in, S().ak_onion_out))
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien, poser, rien, regle(ak_onion=False), *vu("rien"), regle(ak_onion=True), op("pelure_do", do="OPEN"), rien, rien, quand(lambda: any(volet.barres.zones.values()), 2, 60),
 shot("auto"), lambda: ok("au départ, le dégradé régulier", not S().ak_onion_hand and V("IN", 0) == .5 and V("IN", 1) == .25 and V("IN", 2) == 0),
 *tire(("IN1", .3), ("IN1", .9)), lambda: ok("tirer une barre règle ce dessin", S().ak_onion_hand and env(V("IN", 1), .9) and env(V("IN", 0), .5) and env(V("OUT", 0), .5), volet.bars(S(), "IN")),
 *tire(("OUT0", .5), ("OUT0", .15)), lambda: ok("et l'autre côté à part", env(V("OUT", 0), .15) and env(V("IN", 1), .9), volet.bars(S(), "OUT")), *vu("tire"), cible, dessous_dessus, sauve,
 lambda: bpy.ops.ed.undo(), rien, rien, lambda: ok("Cmd+Z rend la barre d'avant", env(V("OUT", 0), .5) and env(V("IN", 1), .9), (V("OUT", 0), V("IN", 1))),
 *tire(("OUT0", .8), ("OUT1", .6), ("OUT2", .4), ("OUT3", .2)), lambda: ok("passer sur les barres les règle à la suite", all(env(V("OUT", i), v) for i, v in enumerate((.8, .6, .4, .2))) and S().ak_onion_out == 4, volet.bars(S(), "OUT")),
 *tire(("IN0", .7), ("IN0", .4), alt=True), lambda: ok("Alt : les deux côtés pareils", env(V("IN", 0), .4) and env(V("OUT", 0), .4), (V("IN", 0), V("OUT", 0))),
 *tire(("IN0", .4), ("IN0", .2), shift=True), lambda: ok("Maj : toutes ensemble, en gardant leurs rapports", env(V("IN", 0), .2) and env(V("OUT", 0), .2) and env(V("OUT", 1), .3), (volet.bars(S(), "IN"), volet.bars(S(), "OUT"))),
 lambda: clic(*ou("OUT1", quoi="NUM")), rien, rien, lambda: ok("un clic sur le numéro éteint ce dessin", V("OUT", 1) == 0 and V("OUT", 2) > 0, volet.bars(S(), "OUT")),
 lambda: clic(*ou("OUT1", quoi="NUM")), rien, rien, lambda: ok("un autre le rallume", env(V("OUT", 1), .3), V("OUT", 1)),
 lambda: ev(*ou("IN0", .2)), lambda: ev(*ou("IN0", .2), "LEFTMOUSE", "PRESS"), lambda: ev(*ou("IN0", .9)), rien, esc, rien, rien, lambda: ok("Échap annule le geste", env(V("IN", 0), .2) and not volet.hold["key"], V("IN", 0)), lambda: ev(*ou("IN0", .9), "LEFTMOUSE", "RELEASE"), rien,
 lambda: clic(*ou("", quoi="NOW")), rien, rien, lambda: ok("le milieu éteint la pelure", not S().ak_onion), *vu("eteinte"), lambda: ok("plus un fantôme", force("eteinte", PLACE[6]) < .02, force("eteinte", PLACE[6])), lambda: clic(*ou("", quoi="NOW")), rien, rien,
 regle(ak_onion_line=True), *tire(("IN0", .5), ("IN0", 1)), *vu("contour"), regle(ak_onion_line=False), regle(ak_onion_color_in=(0, 1, 0)), *vu("vert"),
 lambda: (lambda c: ok("la couleur choisie se voit", c[1] > c[0] + .2 and c[1] > c[2] + .2, c))(pix("vert", PLACE[6], 1)),
 op("pelure_do", do="EVEN"), rien, rien, lambda: ok("retour au dégradé régulier", not S().ak_onion_hand), shot("fin")]
deroule(LL, .1)
