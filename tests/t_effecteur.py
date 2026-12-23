# Effecteur de copies : une zone change la taille, la rotation, la place, la couleur et l'opacité des copies qu'elle traverse
import sys, os, time, math, subprocess; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import fx, fx_rope, layers
C, O, T = bpy.context, bpy.ops.nemo_kit, fx_rope.T
def regle(o, i, **v):
    k = next(k for n, k, _ in fx.stack(o) if n == i)
    for q in v: fx.set_param(o, i, next(p for p in fx.FX[k][3] if p[0] == q), v[q])
    C.view_layer.update()
def copies(o):
    """Chaque copie : milieu, échelle, angle, mesurés sur ce que Blender dessine"""
    C.view_layer.update(); out = []
    for n in C.evaluated_depsgraph_get().object_instances:
        if n.is_instance and n.parent and n.parent.original == o:
            B = [n.matrix_world @ Vector(b) for b in n.object.bound_box]; m = sum(B, Vector()) / 8; s = n.matrix_world.to_scale(); out.append((round(m.x, 3), round(m.y, 3), round(s.x, 3), round(math.degrees(n.matrix_world.to_euler().z), 1)))
    return out
if "--rejoue" in sys.argv: rendu("e_rejoue", 20); sys.exit()
compo(640, 360, (.012, .02, .09)); JAUNE = (1, .75, .1)
O.add_layer("EXEC_DEFAULT", kind="RECT", color=JAUNE); o = C.object; o.name = "Points"; o.scale = (.1, .1, 1); o.location = (-2.5, 1, 0); T().pick(C, [o]); C.view_layer.objects.active = o; C.view_layer.update(); w = o.dimensions.x
O.fx_add(kind="repeat"); i = fx.stack(o)[0][0]; regle(o, i, n=11, x=500); a = rendu("e_a"); n0 = len(copies(o))
regle(o, i, rangs=1, pas_y=500); b = rendu("e_b"); ok("une rangée : dessin inchangé", all(a(x, y) == b(x, y) for x in range(0, 640, 7) for y in range(0, 360, 7)))
regle(o, i, rangs=5); c = rendu("e_c"); ok("cinq rangées", proche(c(220, 80), c(220, 280), 6) and c(220, 80)[0] > 200 and c(420, 80)[0] > 200 and c(420, 50)[0] < 60, (c(220, 80), c(220, 280), c(420, 50)))
O.fx_add(kind="effector"); j = fx.stack(o)[-1][0]; z = o[fx.prop(j, "zone")]
ok("un nul « Zone » arrive tout seul", z and z.type == "EMPTY" and z.name == "Zone", z); ok("posé au milieu des copies ou du calque", z.location.z == 0 and abs(z.location.x + 2.5) < 3, z.location[:]); ok("le calque reste choisi", C.object == o and o.select_get())
z.location = (0, 0, 0); regle(o, j, rayon=100, bord=100, ech=200, rot=90, couleur=(1, .05, .3, 1)); P = copies(o)
ok("55 copies", len(P) == 55, len(P)); mid = min(P, key=lambda p: abs(p[0]) + abs(p[1])); loin = [p for p in P if math.hypot(p[0], p[1]) > .99]; base = loin[0][2]
ok("au centre : taille double, quart de tour", abs(mid[2] / base - 2) < .01 and abs(abs(mid[3]) - 90) < .5, (mid, base)); ok("hors de la zone : rien ne change", all(abs(p[2] - base) < 1e-3 and abs(p[3]) < .1 for p in loin), len(loin))
demi = [p for p in P if abs(p[0]) == .5 and abs(p[1]) < .01]; ok("à mi-rayon : moitié de l'effet", all(abs(p[2] / base - 1.5) < .02 for p in demi) and len(demi) == 2, demi)
d = rendu("e_d"); ok("la couleur change au centre seulement", d(320, 180)[2] > d(320, 180)[1] and proche(d(170, 130), c(170, 130), 6) and c(170, 130)[0] > 200, (d(320, 180), d(170, 130)))
regle(o, j, opacite=0); d = rendu("e_o"); ok("opacité 0 au centre", max(abs(d(320, 180)[k] - d(5, 5)[k]) for k in range(3)) < 8 and proche(d(170, 130), c(170, 130), 6), (d(320, 180), d(5, 5)))
regle(o, j, opacite=100, x=30, y=-40, rot=0, ech=100); P = copies(o); ok("position : le centre se décale à droite et en haut", any(abs(p[0] - .3) < .01 and abs(p[1] - .4) < .01 for p in P))
regle(o, j, x=0, y=0, ech=200, genre=1); P = copies(o); ok("bande : toute la colonne", sum(abs(p[2] / base - 2) < .01 for p in P) == 5); regle(o, j, genre=0, agit=1); P = copies(o); ok("en dehors : l'inverse", sum(abs(p[2] / base - 2) < .01 for p in P) == len(loin), sum(abs(p[2] / base - 2) < .01 for p in P)); regle(o, j, agit=0)
z.scale = (2, 2, 1); P = copies(o); ok("agrandir le nul agrandit la zone", sum(p[2] > base * 1.01 for p in P) > 55 - len(loin)); z.scale = (1, 1, 1)
z.location.x = -2.5; z.keyframe_insert("location", frame=1); z.location.x = 2.5; z.keyframe_insert("location", frame=39); C.view_layer.update()
R = {}
for f in (1, 20, 39, 20): sc.frame_set(f); R.setdefault(f, []).append(copies(o))
ok("la zone traverse", max(R[1][0], key=lambda p: p[2])[0] < -2 < 2 < max(R[39][0], key=lambda p: p[2])[0]); ok("même image quel que soit l'ordre", R[20][0] == R[20][1])
r20 = rendu("e_20", 20); blend = os.path.join(OUT, "effecteur.blend"); bpy.ops.wm.save_as_mainfile(filepath=blend, copy=True)
subprocess.run([bpy.app.binary_path, "--background", blend, "--python", os.path.join(os.environ["AK_TESTS"], "t_effecteur.py"), "--", "--rejoue"], capture_output=True, timeout=80 * 2 * float(os.environ.get("LENT", 1)), stdin=subprocess.DEVNULL)
import numpy as np
def pix(n): return np.array(bpy.data.images.load(os.path.join(OUT, n + ".png"), check_existing=False).pixels[:])
ok("fichier rouvert, rendu à part : mêmes pixels", np.abs(pix("e_20") - pix("e_rejoue")).max() < 2 / 255); z.animation_data_clear(); z.location = (0, 0, 0)
p = fx.path(j, "ech"); fx.set_param(o, j, next(q for q in fx.FX["effector"][3] if q[0] == "ech"), 100.0); o.keyframe_insert(p, frame=1); fx.set_param(o, j, next(q for q in fx.FX["effector"][3] if q[0] == "ech"), 300.0); o.keyframe_insert(p, frame=11); sc.frame_set(1); A = copies(o); sc.frame_set(11); B = copies(o)
ok("échelle au chrono", max(p[2] for p in A) < base * 1.01 and abs(max(p[2] for p in B) / base - 3) < .02); o.animation_data_clear(); regle(o, j, ech=200)
# deux effecteurs, doublon, vrais calques
O.fx_add(kind="effector"); k = fx.stack(o)[-1][0]; ok("un deuxième effecteur, sa zone à lui", o[fx.prop(k, "zone")] != z, o[fx.prop(k, "zone")].name); o[fx.prop(k, "zone")].location = (2, 1, 0); regle(o, k, rayon=60, ech=300, couleur=(.05, .8, .5, 1)); P = copies(o); ok("les deux agissent", abs(max(P, key=lambda p: p[2])[2] / base - 3) < .02 and sum(abs(p[2] / base - 2) < .01 for p in P) == 1, len(P)); f = rendu("e_deux"); ok("chacun sa couleur", f(520, 280)[1] > f(520, 280)[0] and f(320, 180)[0] > f(320, 180)[1], (f(520, 280), f(320, 180)))
T().pick(C, [o]); C.view_layer.objects.active = o; O.duplicate(); d = C.object; regle(d, j, ech=100); ok("doublon indépendant, même zone", d != o and d[fx.prop(j, "zone")] == z and o[fx.prop(j, "ech")] == 200); bpy.data.objects.remove(d)
L = []
for q in range(3): O.add_layer("EXEC_DEFAULT", kind="ELLIPSE", color=(1, .3, .05)); x = C.object; x.scale = (.1, .1, 1); x.location = (q * 1.2 - 1.2, -1.5, 0); L.append(x)
O.add_layer("EXEC_DEFAULT", kind="NULL"); n = C.object; n.location = (0, -1.5, 0); T().pick(C, L + [n]); C.view_layer.objects.active = L[0]; O.fx_add(kind="effector")
ok("plusieurs calques et un nul choisis : ce nul est la zone", all(x[fx.prop(1, "zone")] == n for x in L) and len([x for x in sc.objects if x.type == "EMPTY" and x.name.startswith("Zone")]) == 2)
for x in L: regle(x, 1, rayon=100, ech=200)
D = [copies(x)[0] for x in L]; ok("seul celui du milieu grandit", abs(D[1][2] / D[0][2] - 2) < .01 and abs(D[0][2] - D[2][2]) < 1e-3, D)
g = rendu("e_calques"); fx.add(C, L[1], "stroke"); h = rendu("e_contour"); ok("le contour suit", h(320, 30)[0] > 100, h(320, 30))
regle(o, i, n=40, rangs=25, x=130, pas_y=110); t = time.perf_counter()
for f in range(1, 31): z.location.x = f / 10; C.view_layer.update()
t = (time.perf_counter() - t) / 30; ok("temps", t < .04, f"1000 copies, deux effecteurs : {t * 1000:.1f} ms par image")
print("FIN")
