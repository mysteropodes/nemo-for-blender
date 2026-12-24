"""Dessiner dans l'espace, sans fenêtre : le calque, le plan, les volumes, un vrai geste avec une vue simulée, le rendu de deux côtés"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import math, types, numpy as np
from mathutils import Euler, Matrix, Vector
from bl_ext.user_default.nemo_kit import bucket, brosses as br, espace as es, espace_trait as et, paint
compo(480, 270, (1, 1, 1)); C = bpy.context; s = C.scene; s.frame_set(1); e = s.ak_espace
W, H = 960, 540
ok("la compo à plat passe en perspective", s.camera.data.type == "ORTHO" and es.deepen(C) and s.camera.data.type == "PERSP" and not es.deepen(C))
o = es.new_layer(C); C.view_layer.update(); lay = o.data.layers[0]
ok("un calque 3D, sans l'encre à plat", o.get("ak_espace") and o.get("ak_3d") and paint.MOD not in o.modifiers and es.MOD in o.modifiers and es.active(C))


def vue(m, lens=50):
    """Une vue de 960 x 540 posée à cette place"""
    v = m.inverted(); p = s.camera.calc_matrix_camera(C.evaluated_depsgraph_get(), x=W, y=H)
    r3 = types.SimpleNamespace(view_matrix=v, window_matrix=p, perspective_matrix=p @ v, is_perspective=True, view_rotation=m.to_quaternion(), view_perspective="PERSP")
    return types.SimpleNamespace(scene=s, region=types.SimpleNamespace(width=W, height=H), region_data=r3, object=o, evaluated_depsgraph_get=C.evaluated_depsgraph_get)


face = vue(s.camera.matrix_world.copy()); far = (s.camera.matrix_world.translation).length
cote = vue(Euler((0, math.radians(60), 0)).to_matrix().to_4x4() @ Matrix.Translation((0, 0, far)))
from bpy_extras.view3d_utils import location_3d_to_region_2d as ecran
for k in es.TURN:
    e.kind = k; e.loc = (.3, -.2, .5); m = es.plane(cote); q = es.meet(m, *es.ray(cote, 500, 260)); p = ecran(cote.region, cote.region_data, q)
    ok(f"plan {k} : le point est sur le plan et sous la souris", abs((q - Vector(e.loc)) @ m.col[2].xyz) < 1e-4 and (p - Vector((500, 260))).length < .05, tuple(p))
e.kind = "SIDE"; e.loc = (0, 0, 0); ok("par la tranche : refusé", es.edge_on(face, es.plane(face))); e.kind = "FACE"; ok("de face : accepté", not es.edge_on(face, es.plane(face)))
# volumes
L = [es.add_form(C, k) for k, _n in es.FORMS]; C.view_layer.update(); ok("quatre volumes, jamais au rendu", len(es.forms(s)) == 4 and all(x.hide_render for x in L)); e.forms = False; ok("masqués d'un coup", all(x.hide_get() for x in L)); e.forms = True
for x in L: x.hide_set(True)
b = L[0]; b.hide_set(False); C.view_layer.update(); h = es.on_forms(face, *es.ray(face, W / 2, H / 2)); ok("le rayon touche la boîte de face", h and abs(h[0].z - 1.5) < .01 and h[1].z > .99, h)
ok("poser le plan sur une face", et.pose(cote, W / 2, H / 2) and abs(abs(es.plane(cote).col[2].x) - 1) < .01 and abs(e.loc[0] - 1.5) < .01, tuple(e.loc)); e.loc, e.kind = (0, 0, 0), "FACE"


def geste(ctx, pts, taille=.12, brosse=br.PLAIN):
    """Le vrai geste : mêmes fonctions que la commande, sans la boîte de Blender"""
    br.pick(brosse); g = et.AK_OT_trait_espace; dr = bucket.shown(lay, 1); n0 = len(dr.strokes)
    q = types.SimpleNamespace(ctx=ctx, back=(o.matrix_world @ lay.matrix_local).inverted(), deps=C.evaluated_depsgraph_get() if e.kind == "SHAPES" else None, kind="BRUSH", shade=False)
    x, y = pts[0]; a, d = es.ray(ctx, x, y); near = es.near_stroke(ctx, x, y) if e.snap and not q.deps else None
    q.m = es.plane(ctx, es.on_forms(ctx, a, d)[0] if q.deps else near); unit = es.size_at(ctx, q.m.translation if q.deps else es.meet(q.m, a, d))
    q.wide, q.k = (1 / unit, 1.0) if q.deps else (et.PX, 1 / (et.PX * unit)); q.r = taille / 2
    q.brush = types.SimpleNamespace(color=(.85, .1, .1), strength=1.0, use_pressure_size=False, use_pressure_strength=False); q.look = br.start(q.brush, True)
    q.place = lambda Q: g.place(q, Q); q.home = q.place; q.at = lambda c, x, y: g.at(q, c, x, y)
    q.P = [q.at(ctx, *p) for p in pts]; q.F = [1.0] * len(pts); q.H = list(np.arange(len(pts)) * .01)
    q.look.write(dr, n0, q, False); q.look.write(dr, n0, q, True)
    dr = bucket.shown(lay, 1); P = [np.array([tuple(p.position) for p in st.points]) for st in dr.strokes][n0:]
    return P


t = np.linspace(0, 6.2, 60); rond = np.c_[W / 2 + 150 * np.cos(t), H / 2 + 150 * np.sin(t)]
b.hide_set(True); P = geste(face, rond)[0]; p = np.array([tuple(ecran(face.region, face.region_data, Vector(v))) for v in P])
ok("dessiné de face : à plat, sous la main", np.abs(P[:, 2]).max() < 1e-4 and abs(np.hypot(*(p - (W / 2, H / 2)).T).mean() - 150) < 2, np.abs(P[:, 2]).max())
e.kind, e.snap = "SIDE", False; P = geste(cote, rond)[0]; ok("dessiné de côté : debout, vu de profil", np.abs(P[:, 0]).max() < 1e-3 and np.ptp(P[:, 2]) > 1, np.abs(P[:, 0]).max())
e.kind, e.snap, e.loc = "FACE", True, (0, 0, -3); P = geste(face, rond[:1] + np.c_[np.linspace(0, 100, 20), np.zeros(20)])[0]; ok("partir d'un trait : sa profondeur, pas celle du plan", np.abs(P[:, 2]).max() < .05, P[:, 2].mean())
b = L[2]; b.hide_set(False); C.view_layer.update(); e.kind = "SHAPES"; P = geste(face, np.c_[np.linspace(W / 2 - 250, W / 2 + 250, 30), np.full(30, H / 2.)])[0]; r = np.linalg.norm(P, axis=1); ok("sur la sphère : le trait l'épouse", abs(r - 1.8).max() < .05 and np.ptp(P[:, 2]) > .03, (r.min(), r.max()))
for n in ("Pinceau sec", "Éclaboussures", "Aplat"): k = geste(face, np.c_[np.linspace(W / 2 - 80, W / 2 + 80, 30), np.full(30, H / 2.)], brosse=n); ok(f"{n} sur la sphère", len(k) and all(np.isfinite(q).all() for q in k), len(k))
# rendu : de face, puis la caméra tournée ; le volume guide n'y est pas, le trait garde son épaisseur
L[2].hide_set(True); d = bucket.shown(lay, 1); d.remove_strokes(indices=list(range(len(d.strokes)))); e.kind, e.snap, e.loc = "FACE", False, (0, 0, 0); geste(face, rond, .2); e.kind = "SIDE"; geste(cote, rond, .2)
p = rendu("espace_face"); enc = lambda p: [(x, y) for x in range(0, 480, 2) for y in range(0, 270, 2) if p(x, y)[1] < 128]
F = enc(p); ok("rendu de face : le cercle et la tranche de l'autre", 700 < len(F) < 6000 and p(240, 135)[1] < 128 and p(290, 135)[1] > 200, len(F))
s.camera.matrix_world = Euler((0, math.radians(60), 0)).to_matrix().to_4x4() @ Matrix.Translation((0, 0, far)); p = rendu("espace_cote"); D = enc(p); ok("caméra tournée : les traits ont suivi, toujours pleins", 700 < len(D) < 6000 and p(240, 135)[1] > 200 and p(205, 135)[1] < 128, len(D))
ok("aucun volume au rendu", all(p(x, y)[2] < 128 or p(x, y)[0] > 200 for x in range(0, 480, 5) for y in range(0, 270, 5)))
br.pick(br.PLAIN)
print("FIN")
