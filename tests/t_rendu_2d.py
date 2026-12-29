"""L'export par le moteur 2D : la même image que Blender, les mêmes formats, et Blender prend le relais dès qu'il le faut. Rien ne reste dans le projet."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import film_2d, finesse, fx, lit_formes, rendu_2d
from bl_ext.user_default.nemo_kit.moteur_2d import bibliotheque
C, O = bpy.context, bpy.ops.nemo_kit
def calque(kind, nom, x=0, e=.3, **k): O.add_layer("EXEC_DEFAULT", kind=kind, **k); o = C.object; o.name = nom; o.location.x, o.scale = x, (e, e, 1); return o
def compte(): return {k: len(getattr(bpy.data, k)) for k in ("scenes", "objects", "collections", "cameras", "meshes", "curves", "materials", "images", "node_groups", "actions")}
def exporte(nom, kind="PNG", **k): return O.export("EXEC_DEFAULT", filepath=os.path.join(OUT, nom), kind=kind, **k)
def lit(nom, f):
    p = next((os.path.join(OUT, n) for n in sorted(os.listdir(OUT)) if n.startswith(nom) and n.endswith(f"{f:04d}.png")), None)
    if p is None: return np.zeros((1, 4))
    i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i)
    a = a.reshape(-1, 4) * 255; a[:, :3] *= a[:, 3:] / 255; return a
def pareil(a, b, combien=.6): x, y = lit(a, 2), lit(b, 2); e = np.abs(x - y) if x.shape == y.shape else np.full(1, 255.0); return x.max() > 100 and e.mean() < combien, (round(float(e.mean()), 2), round(float(e.max())))
par = lambda: rendu_2d.dernier.get("par")
compo(w=320, h=180, color=(.02, .05, .1)); sc.frame_start, sc.frame_end = 1, 3
r = calque("ELLIPSE", "Rond", -1); r.keyframe_insert("location", frame=1); r.location.x = 1; r.keyframe_insert("location", frame=3); calque("RECT", "Carré", 1); calque("TEXT", "Mot", 0)
v = calque("ELLIPSE", "Tracé", -1.4, .07); v.location.y = .7; q = fx.prop(fx.add(C, v, "trim"), "fin"); v[q] = 0.0; v.keyframe_insert(f'["{q}"]', frame=1); v[q] = 100.0; v.keyframe_insert(f'["{q}"]', frame=2)      # vide à la première image, plein à la deuxième
g = calque("RECT", "Repère", 0, 1); g.ak_guide = True; C.view_layer.update(); sc.frame_set(2)
exporte("blender", moteur="BLENDER"); ok("Blender choisi : Blender", par() == "Blender")
if not bibliotheque():
    exporte("auto"); ok("sans moteur pour cet ordinateur : Blender, et le film est là", par() == "Blender" and pareil("auto", "blender", .01)[0], rendu_2d.dernier); print("FIN", flush=True); sys.exit()
xy = np.array([(0, 0), (4, 0), (4, 4), (0, 4), (2, 1e-9)], float); debut, taille = np.array([0, 4]), np.array([4, 3])      # un éclat presque plat, sur le bord de sa voisine
aires = lambda t, p: [float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)) / 2) for q in np.split(p, np.cumsum(t)[:-1])]
for nom, B in (("un éclat dehors", np.array([0, 1, 2, 3, 0, 4, 1])), ("un éclat dedans", np.array([0, 1, 2, 3, 0, 1, 4]))):
    t, p = lit_formes.contours(xy, lit_formes._aretes(xy, B, debut, taille), np.ones(2, bool)); ok("un contour qui ne se referme pas se dessine face par face, " + nom, abs(sum(aires(t, p)) - 16) < 1e-3, (t.tolist(), aires(t, p)))
avant, reglages = compte(), (sc.render.engine, sc.render.filepath, sc.view_settings.view_transform, sc.frame_current)
exporte("auto"); ok("une compo neuve : le moteur 2D", par() == "moteur 2D", rendu_2d.dernier); ok("la même image, sans le repère", *pareil("auto", "blender"))
ok("rien ne reste", compte() == avant, (avant, compte())); ok("la compo garde ses réglages", (sc.render.engine, sc.render.filepath, sc.view_settings.view_transform, sc.frame_current) == reglages)
ok("rien ne reste dans Blender", film_2d._avant not in bpy.app.handlers.render_pre and not film_2d._film and not film_2d.AK_Moteur2D.is_registered)
for kind, fin in (("MP4", ".mp4"), ("PRORES", ".mov"), ("WEBM", ".webm")):
    exporte("film_" + kind, kind); f = [n for n in os.listdir(OUT) if n.startswith("film_" + kind) and n.endswith(fin)]; ok(kind, par() == "moteur 2D" and f and os.path.getsize(os.path.join(OUT, f[0])) > 500, (rendu_2d.dernier, f))
exporte("jpg", image="JPEG"); ok("JPEG", par() == "moteur 2D" and any(n.startswith("jpg") for n in os.listdir(OUT)), rendu_2d.dernier)
exporte("seize", image="PNG16"); ok("16 bits : Blender", par() == "Blender" and "8 bits" in rendu_2d.dernier["raison"], rendu_2d.dernier)
exporte("moitie", size="50"); ok("une autre taille : Blender", par() == "Blender", rendu_2d.dernier)
cam = sc.camera.data; cam.dof.use_dof = True; exporte("profondeur"); ok("un flou de profondeur : Blender", par() == "Blender" and any(m in rendu_2d.dernier["raison"] for m in ("profondeur", "depth", "景深")), rendu_2d.dernier); cam.dof.use_dof = False
sc.compositing_node_group = n = bpy.data.node_groups.new("à moi", "CompositorNodeTree"); exporte("refus"); ok("ce que le moteur ne sait pas : Blender, avec la raison", par() == "Blender" and rendu_2d.dernier["raison"], rendu_2d.dernier); sc.compositing_node_group = None; bpy.data.node_groups.remove(n)
vrai, repris = film_2d.lit_instants.dessine, []; rendu_2d.REPRISE.append(lambda: repris.append(1))
def casse(compo, m, f, *k):
    if f == 3: raise KeyError("en route")
    return vrai(compo, m, f, *k)
film_2d.lit_instants.dessine = casse; exporte("panne"); film_2d.lit_instants.dessine = vrai
ok("une panne au milieu du film : Blender le refait en entier", par() == "Blender" and "en route" in rendu_2d.dernier["raison"] and repris == [1], rendu_2d.dernier); ok("et c'est bien son image", *pareil("panne", "blender", .01)); ok("rien ne reste après la panne", compte() == avant, (avant, compte()))
q = r; C.view_layer.objects.active = q; q.select_set(True); O.fx_add("EXEC_DEFAULT", kind="shadow"); exporte("ombre"); ok("une ombre, calque bien en face : le moteur", par() == "moteur 2D", rendu_2d.dernier)
q.rotation_euler.x = .6; exporte("penchee"); a = par(); exporte("penchee_blender", moteur="BLENDER"); ok("un calque penché avec son ombre : le moteur, et l'image de Blender", a == "moteur 2D" and pareil("penchee", "penchee_blender")[0], (a, pareil("penchee", "penchee_blender")))
del q[next(k for k in q.keys() if k.endswith("_juste"))]; exporte("ancienne"); ok("l'ombre d'un ancien projet, qui passe devant son calque penché : Blender", par() == "Blender" and rendu_2d.dernier["raison"], rendu_2d.dernier); q.rotation_euler.x = 0
del sc[finesse.MARQUE]; exporte("vieux"); ok("un ancien projet : Blender, comme avant", par() == "Blender", rendu_2d.dernier); exporte("vieux2", moteur="RAPIDE"); ok("un ancien projet, moteur demandé", par() == "moteur 2D", rendu_2d.dernier)
