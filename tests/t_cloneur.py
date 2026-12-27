# Duplicateur animé : place, nombre, arrivée, tracé, forme remplie, plusieurs dessins, retard ; animé, relu sans l'extension
import sys, os, math, subprocess; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from mathutils import Vector
if "--rejoue" in sys.argv: rendu("c_rejoue", 12); sys.exit()
from bl_ext.user_default.nemo_kit import cloneur_table as table, fx, fx_rope
C, O, T = bpy.context, bpy.ops.nemo_kit, fx_rope.T
def regle(o, i, **v):
    k = next(k for n, k, _ in fx.stack(o) if n == i)
    for q in v: fx.set_param(o, i, next(p for p in fx.FX[k][3] if p[0] == q), v[q])
    C.view_layer.update()
def copies(o):
    """Chaque copie : x, y, échelle, angle, tels que Blender les dessine"""
    C.view_layer.update(); out = []
    for n in C.evaluated_depsgraph_get().object_instances:
        if n.is_instance and n.parent and n.parent.original == o:
            B = [n.matrix_world @ Vector(b) for b in n.object.bound_box]; m = sum(B, Vector()) / 8; s = n.matrix_world.to_scale(); out.append((round(m.x, 3), round(m.y, 3), round(s.x, 3), round(math.degrees(n.matrix_world.to_euler().z), 1)))
    return out
def largeurs(o):
    """La largeur dessinée de chaque copie, de gauche à droite"""
    out = []
    for n in C.evaluated_depsgraph_get().object_instances:
        if n.is_instance and n.parent and n.parent.original == o: X = [(n.matrix_world @ Vector(b)).x for b in n.object.bound_box]; out.append((sum(X), round(max(X) - min(X), 2)))
    return [w for _x, w in sorted(out)]
def choisir(o): T().pick(C, [o]); C.view_layer.objects.active = o; C.view_layer.update()
def carre(x=0, y=0, taille=.1):
    O.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, .75, .1)); o = C.object; o.scale = (taille, taille, 1); o.location = (x, y, 0); choisir(o); return o
compo(640, 360, (.012, .02, .09)); o = carre(taille=1); O.fx_add(kind="cloneur"); i = fx.stack(o)[0][0]
P = copies(o); ok("à la pose : 24 copies, toutes dans la compo", len(P) == 24 and all(abs(p[0]) < 3.2 and abs(p[1]) < 1.8 for p in P), P[:3])
w = 4 * P[0][2]; ok("et aucune ne couvre sa voisine", abs(P[1][0] - P[0][0]) > w, (P[1][0] - P[0][0], w))
for n in table.MODELS:
    O.cloneur_model("EXEC_DEFAULT", i=i, name=n); P = copies(o); ok(f"modèle {n}", len(P) >= 12 and max(abs(p[1]) for p in P) < 2.2, len(P))
# beaucoup de copies restent à leur rang : le calque du dessus les cache toutes, celui du dessous n'en cache aucune
from bl_ext.user_default.nemo_kit import index
def epaisseur(o): C.view_layer.update(); Z = [n.matrix_world.translation.z for n in C.evaluated_depsgraph_get().object_instances if n.is_instance and n.parent and n.parent.original == o]; return max(Z) - min(Z)
for n in [n for n in table.MODELS if not table.MODELS[n].get("espace")]:
    O.cloneur_model("EXEC_DEFAULT", i=i, name=n)
    ok(f"modèle {n} : tient dans l'épaisseur d'un calque", epaisseur(o) < index.STEP / 2, epaisseur(o))
O.cloneur_model("EXEC_DEFAULT", i=i, name="Tournesol"); C.view_layer.update()
O.add_layer("EXEC_DEFAULT", kind="RECT", color=(0, 1, 0)); haut = C.object; haut.scale = (.5, .5, 1); im = rendu("c_dessus", sc.frame_end); V = [im(x, y) for x in range(300, 341, 4) for y in range(165, 196, 3)]
ok("un calque posé au-dessus de 240 copies les cache", all(v[1] > 200 and v[0] < 60 for v in V), sorted(set(V))[:4])
ok("et le duplicateur se voit autour", len({im(x, 180) for x in range(100, 540, 5)}) > 5); bpy.data.objects.remove(haut); sc.frame_set(1)
bpy.data.objects.remove(o); o = carre(); O.fx_add(kind="cloneur"); i = fx.stack(o)[0][0]
base = dict(dispo=0, n=5, x=1000, y=0, ech=100, centre=0); regle(o, i, **base); P = sorted(copies(o)); ok("ligne centrée", [p[0] for p in P] == [-2, -1, 0, 1, 2], P); regle(o, i, centre=1); ok("ligne depuis le calque", sorted(p[0] for p in copies(o)) == [0, 1, 2, 3, 4])
regle(o, i, dispo=1, centre=0, n=3, rangs=2, pas_y=1000, decale=50); P = copies(o); ok("quinconce : une demi-case", len(P) == 6 and len({p[0] for p in P}) == 6, P); regle(o, i, decale=0)
regle(o, i, dispo=2, n=4, rayon=1000, oriente=1); P = copies(o); ok("cercle : la première en haut, puis dans le sens des aiguilles", [p[:2] for p in P] == [(0, 1), (1, 0), (0, -1), (-1, 0)] and abs(P[1][3] + 90) < .2, P)
regle(o, i, arc=180, n=3); ok("un demi-cercle va jusqu'au bout", [p[:2] for p in copies(o)] == [(0, 1), (1, 0), (0, -1)]); regle(o, i, arc=360)
for d in (3, 4): regle(o, i, dispo=d, n=50); P = copies(o); ok(("spirale", "tournesol")[d - 3], len(P) == 50 and max(math.hypot(*p[:2]) for p in P) < 1.001 and len(set(P)) == 50)
# le nombre et l'arrivée au chrono
regle(o, i, **base); q = lambda k: next(p for p in fx.FX["cloneur"][3] if p[0] == k)
for f, v in ((1, 2), (11, 12)): fx.set_param(o, i, q("n"), float(v)); o.keyframe_insert(fx.path(i, "n"), frame=f)
N = []
for f in (1, 6, 11, 6): sc.frame_set(f); N.append(len(copies(o)))
ok("le nombre s'anime", N[0] == 2 and N[2] == 12 and N[1] == N[3] == 7, N); o.animation_data.action = None; regle(o, i, n=5, etal=80, rebond=0, ordre=0, venue=50)
S = [p[2] for p in sorted(copies(o))]; ok("à mi-arrivée : les premières sont là, pas les dernières", abs(S[0] - .1) < 1e-3 and S[-1] < .001 and S == sorted(S, reverse=True), S)
regle(o, i, ordre=1); ok("ordre inverse", [p[2] for p in sorted(copies(o))] == S[::-1]); regle(o, i, ordre=2); Z = [p[2] for p in sorted(copies(o))]; ok("du centre", Z[2] == max(Z) and Z == Z[::-1], Z)
regle(o, i, ordre=0, rebond=100); G = []
for v in range(0, 101, 5): regle(o, i, venue=v); G.append(max(p[2] for p in copies(o)))
ok("rebond : dépasse, puis se pose", max(G) > .115 and abs(G[-1] - .1) < 1e-3, max(G)); regle(o, i, venue=100, rebond=0)
regle(o, i, hpos=300, hrot=40, hech=50); A = copies(o); sc.frame_set(9); sc.frame_set(2); ok("hasard : le même à chaque image", A == copies(o) and len({p[2] for p in A}) > 2); regle(o, i, graine=2); ok("un autre tirage", A != copies(o)); regle(o, i, hpos=0, hrot=0, hech=0, graine=1)
regle(o, i, wy=500); sc.frame_set(1); A = copies(o); sc.frame_set(9); ok("la vague avance sans clé", A != copies(o)); regle(o, i, wy=0)
# un tracé, une forme, d'autres dessins
d = bpy.data.curves.new("Route", "CURVE"); d.dimensions = "2D"; s = d.splines.new("POLY"); s.points.add(1); s.points[0].co, s.points[1].co = (-2, 1, 0, 1), (2, 1, 0, 1); r = bpy.data.objects.new("Route", d); sc.collection.objects.link(r)
regle(o, i, dispo=5, trace=r); ok("le long d'un tracé, d'un bout à l'autre", sorted(p[:2] for p in copies(o)) == [(-2, 1), (-1, 1), (0, 1), (1, 1), (2, 1)], copies(o)); regle(o, i, fin=50); ok("jusqu'à la moitié", abs(max(p[0] for p in copies(o))) < 1e-3)
r.location.y = -2; ok("le tracé bouge : les copies suivent", all(p[1] == -1 for p in copies(o))); r.location.y = 0; regle(o, i, fin=100)
O.add_layer("EXEC_DEFAULT", kind="ELLIPSE", color=(1, 0, 0)); e = C.object; e.scale = (.5, .5, 1); choisir(o); regle(o, i, dispo=6, trace=e, n=100); P = copies(o); ok("dans une forme : environ le nombre demandé, toutes dedans", 80 < len(P) < 135 and all(math.hypot(*p[:2]) < 1.02 for p in P), len(P))
regle(o, i, dispo=0, n=6, carte2=e); e.hide_render = True; P = largeurs(o); ok("deux dessins, chacun son tour, chacun à sa taille", P == [.4, 2] * 3, P)
im = rendu("c_deux"); ok("chacun garde sa couleur", any(im(x, 180)[0] > 200 and im(x, 180)[1] < 90 for x in range(0, 640, 4)) and any(im(x, 180)[1] > 180 for x in range(0, 640, 4))); regle(o, i, carte2=None)
# couleurs, opacité, effecteur
regle(o, i, n=5, teinte=1, couleur=(1, 0, 0, 1), couleur2=(0, 0, 1, 1)); im = rendu("c_teinte"); a, b = im(120, 180), im(520, 180); ok("couleur de la première à la dernière", a[0] > 200 and a[2] < 90 and b[2] > 200 and b[0] < 90, (a, b))
regle(o, i, popa=0); im = rendu("c_opa"); ok("opacité de la dernière", proche(im(520, 180), im(5, 5), 8) and im(120, 180)[0] > 200); regle(o, i, popa=100)
O.fx_add(kind="effector"); j = fx.stack(o)[-1][0]; z = o[fx.prop(j, "zone")]; z.location = (0, 0, 0); regle(o, j, rayon=60, ech=200); P = sorted(copies(o)); ok("l'effecteur agit sur ces copies", abs(P[2][2] / P[0][2] - 2) < .02, P); choisir(o); O.fx_edit(do="REMOVE", i=j)
# chaque copie refait le mouvement du calque un peu plus tard
for f, y in ((1, 0), (11, 1)):
    o.location.y = y; o.keyframe_insert("location", index=1, frame=f)
for c in T().curves_of(o):
    for k in c.keyframe_points: k.interpolation = "LINEAR"
regle(o, i, suite=1, retard=2); from bl_ext.user_default.nemo_kit import fx_time
sc.frame_set(9); fx_time.settle(sc); C.view_layer.update(); P = sorted(copies(o)); ok("retard : deux images de plus à chaque copie", all(abs(p[1] - (.8 - .2 * k)) < .002 for k, p in enumerate(P)) and [round(p[0], 2) for p in P] == [-2, -1, 0, 1, 2], P)
a = rendu("c_12", 12); blend = os.path.join(OUT, "cloneur.blend"); bpy.ops.wm.save_as_mainfile(filepath=blend, copy=True)
subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", blend, "--python", os.path.join(os.environ["AK_TESTS"], "t_cloneur.py"), "--", "--rejoue"], capture_output=True, timeout=160 * float(os.environ.get("LENT", 1)), stdin=subprocess.DEVNULL)
import numpy as np
def pix(n): return np.array(bpy.data.images.load(os.path.join(OUT, n + ".png"), check_existing=False).pixels[:])
ok("rouvert sans l'extension : mêmes pixels", np.abs(pix("c_12") - pix("c_rejoue")).max() < 2 / 255)
print("FIN")
