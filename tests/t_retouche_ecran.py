"""À l'écran, sur une vidéo : un masque dessiné suit le sujet, se corrige et repart d'ici ; un détourage troué se retouche au pinceau, et la retouche suit le sujet sur les autres images. Échap et annuler ne laissent rien"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np, sujet_qui_bouge as v
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as vers
from bl_ext.user_default.nemo_kit import caches, footage, fx_noeuds, masque_suit as ms, masques, mattes, pen_points, roto_auto, roto_moteur, roto_retouche as rr, trace, track_points
D, MA = os.path.join(OUT, "sujet"), os.path.join(OUT, "sujet_masques"); K0 = 8     # l'image de départ (0 à N - 1)
TROU, TACHE = (170, 170, 26), (120, 260, 20)            # ce qui manque au sujet, à la première image ; ce qui est en trop sur le fond, à l'image de départ
o = lambda: bpy.data.objects[R["o"]]
f = lambda i: S().frame_start + i
tache = lambda i: np.hypot(v.X - TACHE[0] + 3 * (i - K0), v.Y - TACHE[1]) < TACHE[2]      # le fond glisse de 3 points par image


def debut():
    for d in (D, MA): os.makedirs(d, exist_ok=True)
    for i in range(v.N):
        v.png(bpy, v.image(i), os.path.join(D, f"s_{i + 1:03d}.png")); m = (v.forme(i) & ~v.rond(i, *TROU) | tache(i))[..., None] * 1.0; v.png(bpy, np.concatenate([m, m, m, np.ones_like(m)], -1), os.path.join(MA, f"m_{i + 1:05d}.png"))
    with vue(): R["o"] = footage.add_image(bpy.context, os.path.join(D, "s_001.png"), True).name
    S().frame_set(f(K0)); T.pick(bpy.context, [o()])


def ecran(p):
    """Un point de la vidéo (cases, y vers le haut) → sa place dans la fenêtre"""
    q, g = track_points.local(o(), (p[0] / v.L, p[1] / v.H)), G("VIEW_3D", "WINDOW"); q = vers(g, A("VIEW_3D").spaces.active.region_3d, o().matrix_world @ Vector((*q, 0))); return g.x + q.x, g.y + q.y


# ----- le masque dessiné
def dessine():
    from bl_ext.user_default.nemo_kit import plume_masque
    P = v.va(v.M(K0), v.C + np.array([(-90, -60), (90, -60), (90, 60), (-90, 60)])); L = [track_points.local(o(), (x / v.L, y / v.H)) for x, y in P]
    cu = bpy.data.curves.new("m", "CURVE"); cu.dimensions = "2D"; sp = cu.splines.new("BEZIER"); sp.bezier_points.add(3); sp.use_cyclic_u = True
    for p, q in zip(sp.bezier_points, L): p.co = p.handle_left = p.handle_right = (*q, 0); p.handle_left_type = p.handle_right_type = "FREE"
    x = bpy.data.objects.new("m", cu); S().collection.objects.link(x); x.matrix_world = o().matrix_world; q = o().ak_mattes.add(); q.obj, q.dessin = x, True; masques.adopt(o(), q); mattes.settle(S()); bpy.context.view_layer.update(); R["x"] = x.name
x = lambda: bpy.data.objects[R["x"]]
def suit(sens):
    def g():
        T.pick(bpy.context, [o()])
        with vue(): ok("la commande part", bpy.ops.nemo_kit.masque_suit("INVOKE_DEFAULT", sens=sens) == {"RUNNING_MODAL"})
    return g
def loin(i, dx=0):
    """De combien le tracé s'écarte de sa vraie place à l'image i, en points de la vidéo"""
    lo, hi = track_points.frame(o()); m = x().matrix_parent_inverse @ x().matrix_basis; P = np.array([(m @ Vector((*p[1:3], 0)))[:2] for p in trace.at(x(), f(i))[0][1:]]); P = (P - lo) / (hi - lo) * (v.L, v.H); return float(abs(P - v.va(v.M(i), v.C + np.array([(-90, -60), (90, -60), (90, 60), (-90, 60)])) - (dx, 0)).max())
def suivi():
    E = [loin(i) for i in range(v.N)]; ok("le masque suit le sujet sur toute la vidéo", max(E) < 1, round(max(E), 2)); ok("une clé par image", len(trace.curve(x()).keyframe_points) == v.N)
    S().frame_set(f(15)); ok("la forme montrée est celle de l'image", abs(x().data.splines[0].bezier_points[0].co.x - trace.at(x(), f(15))[0][1][1]) < 1e-4)
def corrige():
    S().frame_set(f(10)); P = pen_points.read(x().data); lo, hi = track_points.frame(o()); d = 12 / v.L * (hi - lo)[0]
    for q in P[0]["pts"]:
        for j in range(3): q[j].x += d
    pen_points.write(x().data, P); trace.key(x(), f(10))
def reparti(): E = [loin(i, 0) for i in range(10)], [loin(i, 12 if i == 10 else 0) for i in (10,)], loin(15); ok("corrigé puis relancé : ce qui précède ne bouge pas, la suite repart de la correction", max(E[0]) < 1 and E[1][0] < 1 and 8 < E[2] < 18 and len(trace.curve(x()).keyframe_points) == v.N, E)


# ----- le détourage retouché
def detoure():
    masques.drop(o(), 0); S().frame_set(f(K0)); roto_auto.pose(bpy.context, o(), MA, 1, 1); T.pick(bpy.context, [o()]); bpy.ops.ed.undo_push(message="détouré"); R["d"] = len(dossiers())
dossiers = lambda: [d for d in os.listdir(roto_auto.rangement.dossier("detourages")) if d.startswith("s_001")]
def lance():
    rr._regle.update(rayon=8.0, portee=6); T.pick(bpy.context, [o()])
    with vue(): ok("l'outil s'ouvre", bpy.ops.nemo_kit.roto_retouche("INVOKE_DEFAULT") == {"RUNNING_MODAL"})
def peint(z, **m):
    """Un aller et retour de pinceau sur ce rond, à l'image K0"""
    def g():
        a, r = np.array(z[:2]) if z is TACHE else v.va(v.M(K0), z[:2]), z[2]; L = [ecran(a + (dx, dy)) for n, dy in enumerate(range(-r, r + 1, 6)) for dx in ((-r, r) if n % 2 else (r, -r))]
        ev(*L[0], **m); ev(*L[0], "LEFTMOUSE", "PRESS", **m); [ev(*p, **m) for p in L]; ev(*L[-1], "LEFTMOUSE", "RELEASE", **m); ev(*L[-1])
    return g
def frappe(k, **m): return lambda: touche(k, **m)
calme = quand(lambda: not rr._etat or not rr._etat["s"].file)
lit = lambda i: roto_moteur.relit(bpy.path.abspath(os.path.join(rr._dossier(rr.masques_de(o())), f"m_{i + 1:05d}.png"))) > .5
def juge():
    E = []
    for i in range(v.N): m = lit(i); E.append((float(m[v.rond(i, *TROU)].mean()), float(m[tache(i)].mean()), float((m ^ v.forme(i)).mean())))
    ok("le trou est bouché sur toutes les images", min(e[0] for e in E) > .97, [round(e[0], 3) for e in E]); ok("la tache est enlevée partout", max(e[1] for e in E) < .03, [round(e[1], 3) for e in E]); ok("le reste ne bouge pas", max(e[2] for e in E) < .012, round(max(e[2] for e in E), 4)); ok("une seule nouvelle suite", len(dossiers()) == R["d"] + 1)
def annule():
    with vue(): bpy.ops.ed.undo()
def ancien(): ok("annuler : l'ancien détourage revient", rr._dossier(rr.masques_de(o())) == MA, rr._dossier(rr.masques_de(o())))
def rien_de_plus(): ok("Échap : ni fichier, ni changement", not rr._etat and len(dossiers()) == R["d"] + 1 and rr._dossier(rr.masques_de(o())) == MA)
fini = quand(lambda: not ms._etat); clos = quand(lambda: not rr._etat and not rr._pret)
deroule([esc, rien, debut, rien, dessine, rien, suit("AR"), fini, rien, suivi, shot("0_masque"), corrige, rien, suit("A"), fini, rien, reparti, detoure, rien, rien, lance, rien, shot("1_avant"), peint(TROU), calme, rien, peint(TACHE, alt=True), calme, rien, shot("2_apres"),
         frappe("RIGHT_ARROW"), rien, rien, shot("3_plus_loin"), lambda: ok("deux retouches, suivies partout", [len(c.M) for c in rr._etat["s"].coups] == [v.N] * 2, [(len(c.M), c.perdu) for c in rr._etat["s"].coups]), frappe("RET"), clos, rien, rien, juge, shot("4_fini"), annule, rien, rien, ancien, lance, rien, peint(TROU), calme, esc, rien, rien, rien_de_plus])
