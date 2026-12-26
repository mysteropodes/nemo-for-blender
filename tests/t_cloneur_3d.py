# Duplicateur animé en 3D : sphère, hélice, volume, tours X Y Z, face à la caméra, tracé et surface en 3D, profondeur estompée ; relu sans l'extension
import sys, os, math, subprocess; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from mathutils import Vector
if "--rejoue" in sys.argv: rendu("c3_rejoue", 12); sys.exit()
import numpy as np
from bl_ext.user_default.nemo_kit import cloneur_table as table, fx, fx_rope
C, O, T = bpy.context, bpy.ops.nemo_kit, fx_rope.T
def regle(o, i, **v):
    for q in v: fx.set_param(o, i, next(p for p in fx.FX["cloneur"][3] if p[0] == q), v[q])
    C.view_layer.update()
def copies(o):
    """La matrice de chaque copie, et son milieu"""
    C.view_layer.update(); return [(n.matrix_world.copy(), sum((n.matrix_world @ Vector(b) for b in n.object.bound_box), Vector()) / 8) for n in C.evaluated_depsgraph_get().object_instances if n.is_instance and n.parent and n.parent.original == o]
def P(o): return np.array([p for _m, p in copies(o)])
def droit(M): x, y = M.col[0].xyz, M.col[1].xyz; return abs(x.length - y.length) < 2e-3 * x.length and abs(x.dot(y)) < 2e-3 * x.length ** 2
def face(M): return M.col[0].xyz.cross(M.col[1].xyz).normalized()
def choisir(o): T().pick(C, [o]); C.view_layer.objects.active = o; C.view_layer.update()
def carre(taille=.1): O.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, .75, .1)); o = C.object; o.scale = (taille, taille, 1); o.location = (0, 0, 0); choisir(o); return o
compo(640, 360, (.012, .02, .09)); o = carre(); O.fx_add(kind="cloneur"); i = fx.stack(o)[0][0]
A = P(o); ok("à plat au départ : rien en profondeur, champs 3D cachés", np.ptp(A[:, 2]) < .05 and table.idle("gx", lambda k: o.get(fx.prop(i, k), 0)) and not table.idle("espace", lambda k: o.get(fx.prop(i, k), 0)))
regle(o, i, espace=1); B = P(o); ok("en 3D sans rien régler : les mêmes places", np.allclose(A, B, atol=2e-3), np.abs(A - B).max())
# un calque réduit en largeur et en hauteur seulement : la sphère reste ronde, les copies restent carrées
regle(o, i, dispo=7, n=200, rayon=1000, ech=30); L = copies(o); r = [p.length for _m, p in L]; ok("sphère : ronde malgré l'échelle du calque", len(L) == 200 and max(r) < 1.05 and min(r) > .95, (min(r), max(r)))
ok("chaque copie reste carrée", all(droit(m) for m, _p in L)); ok("et regarde dehors", all(abs(face(m).dot(p.normalized())) > .995 for m, p in L)); H = np.array([p for _m, p in L]); ok("répartie partout", all(abs(v) < .03 for v in H.mean(0)) and all(H.std(0) > .5), H.std(0))
O.layer_3d(); o.rotation_euler = (.5, .3, .2); cam = sc.camera; cam.location.x += 2; cam.rotation_euler.y += .3; regle(o, i, oriente=2, gx=40, gy=25); L = copies(o); vue = cam.matrix_world.col[2].xyz.normalized()
ok("vers la caméra, calque et ensemble tournés", all(face(m).dot(vue) > .9995 and droit(m) for m, _p in L), min(face(m).dot(vue) for m, _p in L)); o.rotation_euler = (0, 0, 0); cam.location.x -= 2; cam.rotation_euler.y -= .3; regle(o, i, oriente=1, gx=0, gy=0)
regle(o, i, dispo=8, n=40, brins=2, tours=2, haut3=2000, rayon=500); Q = P(o); ok("hélice : deux brins, face à face, sur la hauteur dite", np.allclose(np.hypot(Q[:, 0], Q[:, 2]), .5, atol=.03) and np.allclose(Q[0::2, [0, 2]], -Q[1::2, [0, 2]], atol=.06) and abs(np.ptp(Q[:, 1]) - 2) < .02, np.ptp(Q, 0))
regle(o, i, dispo=1, n=3, rangs=2, couches=4, x=1000, pas_y=1000, pas_z=1000); Q = P(o); ok("volume : 3 × 2 × 4", len(Q) == 24 and np.allclose(np.ptp(Q, 0), (2, 1, 3), atol=.05) and Q[0][2] > Q[-1][2], np.ptp(Q, 0))
regle(o, i, dispo=2, n=6, anneaux=1, rayon=1000); Q = P(o); ok("tube : quatre cercles l'un derrière l'autre", len(Q) == 24 and abs(np.ptp(Q[:, 2]) - 3) < .05 and np.allclose(np.hypot(Q[:, 0], Q[:, 1]), 1, atol=.01))
# les tours, dans le sens des champs du calque
regle(o, i, dispo=0, n=3, couches=1, x=1000, y=0, pas_z=0, gy=90); Q = P(o); o2 = Vector((1, 0, 0)); o2.rotate(__import__("mathutils").Euler((0, -math.pi / 2, 0))); ok("l'ensemble tourne en Y comme le calque", np.allclose(Q[2], o2, atol=.05), (tuple(Q[2]), tuple(o2)))
regle(o, i, gy=0, gvit=.25); sc.frame_set(1); a = P(o)[2]; sc.frame_set(26); b = P(o)[2]; ok("et tout seul : un quart de tour en une seconde", abs(np.dot(a, b)) < .06, (a, b)); regle(o, i, gvit=0); sc.frame_set(1)
regle(o, i, ry=90); ok("chaque copie tournée en Y : par la tranche", all(abs(face(m).z) < .01 for m, _p in copies(o))); regle(o, i, ry=0, pry=90); L = [abs(face(m).z) for m, _p in copies(o)]; ok("ou de plus en plus", L[0] > .999 and abs(L[1] - .707) < .01 and L[2] < .01, L); regle(o, i, pry=0)
regle(o, i, vz=-2000, vech=100, venue=0, rebond=0); ok("arrivent de l'avant", all(p[2] > 1.9 for p in P(o)), P(o)[:, 2]); regle(o, i, venue=100, pas_z=1000, ordre=7, etal=90, vech=0); regle(o, i, venue=50); S = [m.to_scale().x for m, _p in copies(o)]; ok("de l'avant vers l'arrière", S == sorted(S, reverse=True) and S[0] > S[2] * 5, S); regle(o, i, venue=100, vz=0, pas_z=0)
# un tracé et un volume qui ne sont pas à plat
d = bpy.data.curves.new("Route", "CURVE"); d.dimensions = "3D"; s = d.splines.new("POLY"); s.points.add(1); s.points[0].co, s.points[1].co = (-1, 0, -2, 1), (1, 1, 2, 1); r = bpy.data.objects.new("Route", d); sc.collection.objects.link(r)
regle(o, i, dispo=5, trace=r, n=3); Q = P(o); ok("le long d'un tracé en 3D", np.allclose(Q, [(-1, 0, -2), (0, .5, 0), (1, 1, 2)], atol=.05), Q); v = Vector((2, 1, 4)).normalized(); ok("dans son sens", all(m.col[0].xyz.normalized().dot(v) > .999 for m, _p in copies(o)))
bpy.ops.mesh.primitive_uv_sphere_add(radius=1.5, location=(0, 0, 0)); g = C.object; choisir(o); regle(o, i, dispo=6, trace=g, n=150); L = copies(o); ok("sur la surface d'un volume, posées dessus", len(L) > 90 and all(1.44 < p.length < 1.56 and abs(face(m).dot(p.normalized())) > .98 for m, p in L), len(L)); bpy.data.objects.remove(g); bpy.data.objects.remove(r)
# l'image
regle(o, i, dispo=0, n=2, x=2000, pas_z=1500, ech=150, brume=100); im = rendu("c3_brume"); X = [im(x, 180)[0] for x in range(640)]; ok("la lointaine s'efface, la proche reste", max(X[:320]) > 200 and max(X[320:]) < 60, (max(X[:320]), max(X[320:]))); regle(o, i, brume=0)
n0 = len([m for m in table.MODELS if table.MODELS[m].get("espace")]); bpy.data.objects.remove(o); compo(640, 360, (.012, .02, .09))
for n in [m for m in table.MODELS if table.MODELS[m].get("espace")]:
    o = carre(); O.fx_add(kind="cloneur"); i = fx.stack(o)[0][0]; O.cloneur_model("EXEC_DEFAULT", i=i, name=n); Q = P(o); ok(f"modèle {n} : calque en 3D, compo en perspective", bool(o.get("ak_3d")) and sc.camera.data.type == "PERSP" and len(Q) >= 24, len(Q)); bpy.data.objects.remove(o)
from bl_ext.user_default.nemo_kit.footage import add_image
o = add_image(C, os.path.join(OUT, "c3_brume.png")) or C.object; o = C.object; choisir(o); O.fx_add(kind="cloneur"); i = fx.stack(o)[0][0]; O.cloneur_model("EXEC_DEFAULT", i=i, name="Globe"); ok("sur une photo, un modèle garde ses couleurs", o[fx.prop(i, "teinte")] == 0 and len(P(o)) == 260); bpy.data.objects.remove(o)
O.add_layer("EXEC_DEFAULT", kind="TEXT"); o = C.object; choisir(o); O.fx_add(kind="cloneur"); i = fx.stack(o)[0][0]; O.cloneur_model("EXEC_DEFAULT", i=i, name="Globe"); ok("sur un texte aussi", len(P(o)) == 260 and o[fx.prop(i, "teinte")] == 1); bpy.data.objects.remove(o)
o = carre(); O.fx_add(kind="cloneur"); i = fx.stack(o)[0][0]; O.cloneur_model("EXEC_DEFAULT", i=i, name="Globe"); rendu("c3_12", 12); blend = os.path.join(OUT, "cloneur3.blend"); bpy.ops.wm.save_as_mainfile(filepath=blend, copy=True)
subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", blend, "--python", os.path.join(os.environ["AK_TESTS"], "t_cloneur_3d.py"), "--", "--rejoue"], capture_output=True, timeout=160 * float(os.environ.get("LENT", 1)), stdin=subprocess.DEVNULL)
def pix(n): return np.array(bpy.data.images.load(os.path.join(OUT, n + ".png"), check_existing=False).pixels[:])
ok("rouvert sans l'extension : mêmes pixels", np.abs(pix("c3_12") - pix("c3_rejoue")).max() < 2 / 255)
print("FIN")
