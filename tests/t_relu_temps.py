"""Défauts trouvés en relisant la 0.8.5, partie 5 : le temps et la timeline"""
import os, sys, types; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import anchor, ancre, cle_valeur, comp_layer, comps, dims, dims_lues, folders, graph, graph_edit, index, motion_path as mp, press, remap, tc, temps_lecture as tl, tempo, tempo_ui, temps_video, traj, traj_cles, traj_main, traj_outils, units, workarea
T = units.T(); A = bpy.ops.nemo_kit; D = bpy.data; C = bpy.context
def calque(kind, nom, **k): A.add_layer(kind=kind, **k); o = C.object; o.name = nom; C.view_layer.update(); return o
def seul(*L): T.pick(C, list(L)); C.view_layer.update()
def va(f): C.scene.frame_set(f); C.view_layer.update()
def cles(o, p="location", i=None): return sorted({round(k.co.x, 2) for fc in T.curves_for(o, p, i) for k in fc.keyframe_points})
def pose(o, p, **k):
    for f, v in k.items(): setattr(o, p, v) if len(p) else 0; o.keyframe_insert(p, frame=int(f[1:]))
def dossier_de(*L):
    from bl_ext.user_default.nemo_kit import dossier
    seul(*L); A.folder(do="NEW"); return next(o for o in C.scene.objects if dossier.is_ctl(o) and L[0].name in dossier.folder(o, C.scene).all_objects)

# ---- 1. les clés se posent à l'heure du calque, même si son dossier est étiré ou inversé
for quoi, faire in (("étiré", lambda: A.stretch(k=200)), ("inversé", lambda: A.time(do="REVERSE"))):
    compo(); o = calque("SOLID", "A"); k = dossier_de(o); seul(k); faire(); va(10); vrai = tl.case(tl.clock(C.scene, 10)(o)); seul(o)
    ok(f"dossier {quoi} : le calque est à une autre image que la compo", vrai != 10 and T.here(C, o, "location") == vrai, (vrai, T.here(C, o, "location")))
    T.stopwatch(C, o, "scale") if hasattr(T, "stopwatch") else __import__("bl_ext.user_default.nemo_kit.chrono", fromlist=["x"]).stopwatch(C, o, "scale"); ok(f"dossier {quoi} : le chronomètre", cles(o, "scale") == [vrai], cles(o, "scale"))
    dims_lues.stopwatch(o, "location", 1); ok(f"dossier {quoi} : le chronomètre d'un axe", cles(o, "location", 1) == [vrai], cles(o, "location", 1))
    A.key_here(prop="R"); ok(f"dossier {quoi} : poser une clé", cles(o, "rotation_euler") == [vrai], cles(o, "rotation_euler"))
    anchor.watch(C, o); ok(f"dossier {quoi} : l'ancrage", cles(o, ancre.PATH) == [vrai], cles(o, ancre.PATH))
    A.index(do="ANIM"); ok(f"dossier {quoi} : l'ordre", cles(o, index.PATH) == [vrai], cles(o, index.PATH))
    T.drop_keys(C); fc = T.curves_for(o, "rotation_euler", 2)[0]; fc.keyframe_points[0].select_control_point = True; A.keys_copy(); va(20); seul(o); A.keys_paste(); la = tl.case(tl.clock(C.scene, 20)(o)); ok(f"dossier {quoi} : coller une clé", cles(o, "rotation_euler", 2) == sorted((vrai, la)), (cles(o, "rotation_euler", 2), vrai, la))
compo(); o = calque("SOLID", "A"); k = dossier_de(o); seul(k); A.stretch(k=200); o.location.x = 0; o.keyframe_insert("location", frame=1); o.location.x = 1; o.keyframe_insert("location", frame=11); o.location.x = 5; o.keyframe_insert("location", frame=16); tl_ = tl.when(C.scene, o, 11); va(5)
ok("taper la valeur d'une clé dans un dossier étiré : à la bonne image", tl_ == 22, tl_); T.drop_keys(C); avant = cles(o); r = A.key_value("EXEC_DEFAULT", name=o.name, path="location", index=0, frame=11, value=(300, 0, 0, 0)); fc = T.curves_for(o, "location", 0)[0]
ok("et elle change cette clé-là, sans en ajouter", cles(o) == avant and [round(q.co.y, 2) for q in fc.keyframe_points][0::2] == [0, 5] and abs(fc.keyframe_points[1].co.y - 1) > .1, ([tuple(q.co) for q in fc.keyframe_points], cles(o), r))

# ---- 2. séparer les dimensions d'un calque d'un dossier décalé
compo(); o = calque("SOLID", "A")
for f, v in ((1, (0, 0, 0)), (11, (2, 2, 0)), (21, (4, 0, 0))): o.location = v; o.keyframe_insert("location", frame=f)
traj.adopt(o); traj_cles.set_tangents(o, 11, (-1, 0), (1, 0)); traj.settle(o, True); k = dossier_de(o); seul(k); from bl_ext.user_default.nemo_kit import folder_time; folder_time.natural(k, C.scene, 1, 9, 40); folder_time.sync(C.scene); T.relate(C.scene) if hasattr(T, "relate") else None
def lieux(F): return [(va(f), tuple(round(v, 2) for v in o.matrix_world.translation.xy))[1] for f in F]
F = (9, 14, 19, 24, 29); la = lieux(F); dims.divide(o, "location", True); folder_time.sync(C.scene); ici = lieux(F); ok("séparer les dimensions dans un dossier décalé garde le mouvement", la == ici and len(set(la)) == 5, (la, ici))

# ---- 3. Échap sur une trajectoire : ni clé ni axe en trop
def etat(o): return {i: [tuple(round(v, 3) for v in (*k.co, *k.handle_left, *k.handle_right)) for k in fc.keyframe_points] for i, fc in traj_cles.curves(o).items()}, traj_cles.on(o), tuple(o.delta_location)
def echap(o):
    faux = types.SimpleNamespace(o=o.name, rows={i: graph_edit.read(fc) for i, fc in traj_cles.curves(o).items()}, old=None, done=lambda c, C: None); avant = etat(o); traj.adopt(o); entre = etat(o); mp.AK_OT_path.modal(faux, C, types.SimpleNamespace(type="ESC", value="PRESS")); return avant, entre, etat(o)
compo(); o = calque("SOLID", "A"); o.location.y = .5
for f, v in ((1, 0), (11, 2)): o.location.x = v; o.keyframe_insert("location", index=0, frame=f)
a, m, b = echap(o); ok("Échap : l'axe ajouté pour courber s'en va", a == b and m != a, (a, b))
o.keyframe_insert("location", index=1, frame=6); a, m, b = echap(o); ok("Échap : les clés ajoutées aussi", a == b and m != a, (a, b))

# ---- 4. copier ou couper : chaque moitié a ses clés de couleur
for quoi in ("DUPLICATE", "SPLIT"):
    compo(); o = calque("SOLID", "A", color=(1, 0, 0)); nt = o.active_material.node_tree; n = next(n for n in nt.nodes if n.type in {"RGB", "EMISSION", "BSDF_PRINCIPLED"}); s = n.outputs[0] if n.type == "RGB" else n.inputs[0]
    for f in (1, 20): s.keyframe_insert("default_value", frame=f)
    seul(o); va(10); x = next(iter(set(C.scene.objects))); avant = set(C.scene.objects)
    from bl_ext.user_default.nemo_kit import tl_ops
    r = tl_ops.copy_layers(None, C) if quoi == "DUPLICATE" else tl_ops.split_layers(None, C); n = next(iter(set(C.scene.objects) - avant)); T.move_keys([n], 5)
    F = [[round(k.co.x) for fc in T.curves_of(q.active_material.node_tree) for k in fc.keyframe_points][:2] for q in (o, n)]; ok(f"{quoi} : bouger la copie ne bouge pas la couleur de l'original", F == [[1, 20], [6, 25]], F)

# ---- 5. dessiner un mouvement quand seul X a des clés
compo(); o = calque("SOLID", "A"); [(setattr(o.location, "x", v), o.keyframe_insert("location", index=0, frame=f)) for f, v in ((1, 0), (40, 3))]
traj_main.write(o, 10, [(i * .1, (i * .1) ** 2) for i in range(11)], .01, 0); L = [(va(f), round(o.location.y, 2))[1] for f in (10, 15, 20)]; ok("un geste dessiné garde son vertical quand seul X avait des clés", L[0] < .05 and L[2] > .9, L)
va(1); a = o.location.y; va(40); ok("et le reste du trajet garde sa hauteur", abs(a) < .01 and abs(o.location.y) < .01, (a, o.location.y))
compo(); o = calque("SOLID", "A"); [o.keyframe_insert("location", index=2, frame=f) for f in (1, 9)]; ok("des clés en Z seul", traj_outils.chosen(o, traj_cles.curves(o)) == [1, 9] or traj_outils.chosen(o, traj_cles.curves(o)) == [], traj_outils.chosen(o, traj_cles.curves(o)))

# ---- 6. les temps tapés
s = C.scene; s.ak_tc_start = 0
for img in (False, True):
    s.ak_frames = img
    for n in (-5, 0, 37): t = tc.show(s, n + s.frame_start); ok(f"« {t} » validé sans y toucher", tc.read_time(s, t, n) == n, tc.read_time(s, t, n))
s.ak_frames = False; ok("les autres écritures restent", (tc.read_time(s, "+15", 10), tc.read_time(s, "-15", 40), tc.read_time(s, "2:10", 0), tc.read_time(s, "210", 0), tc.read_time(s, "-0:00:00:03", 0), tc.read_time(s, "x", 0)) == (25, 25, 60, 60, -3, None))

# ---- 7. rogner la durée avec une compo posée, et le tempo avec la zone de travail
compo(); B = C.scene; B.name = "Petite"; o = calque("SOLID", "Dedans"); B.frame_end = 20
A.comp_new() if hasattr(A, "comp_new") else None
if C.scene == B: n = D.scenes.new("Grande"); C.window.scene = n; A.comp_settings(preset="CUSTOM", width=480, height=270, fps=25, seconds=4, mode="2D")
G = C.scene; k = comp_layer.place(C, B, frame=31); s0 = T.span_of(k, G); k.ak_duree = True; a, b = T.span_of(k, G); va(35); im = tl.image(k, 35, G)
r = A.comps(do="CROP" if False else [e.identifier for e in A.comps.get_rna_type().properties["do"].enum_items][-1]); a2, b2 = T.span_of(k, G); ok("rogner la durée avance aussi la compo posée", (a2, b2 - a2) == (G.frame_start, b - a) and G.frame_end == b2 and tl.image(k, 35 - (a - a2), G) == im, ((a, b), (a2, b2), G.frame_end))
compo(); s = C.scene; s.frame_end = 100; s.ak_tempo_on, s.ak_tempo, s.ak_tempo_shift = True, 120, 0; avant = [f for _k, f in tempo.bars(s, 21, 70, 4)]; s.use_preview_range, s.frame_preview_start, s.frame_preview_end = True, 21, 70; workarea.trim(C); ok("raccourcir : les mesures restent sur la musique", [f + 21 - s.frame_start for _k, f in tempo.bars(s, s.frame_start, 50, 4)] == avant, (avant, [f for _k, f in tempo.bars(s, 1, 50, 4)]))
# ---- 8. le tempo tapé, coller, vidéo retournée
def tape(images, pas=.5):
    o = types.SimpleNamespace(hits=[], at=[])
    for i, f in enumerate(images): s.frame_current = f; tempo_ui.AK_OT_tempo_tap.hit(o, C, i * pas)
    return s.ak_tempo_shift
s.frame_end, s.use_preview_range = 50, False; x = tape([31, 44, 6, 18]); ok("la lecture repart du début pendant qu'on tape : le premier temps reste", 1 < x < 1.4, x); x = tape([1, 13, 26]); ok("une première frappe un peu tôt", -.05 < x < .05, x)
compo(); o = calque("SOLID", "Seul"); seul(o); press.copy(C); press._held["names"] = list(press._held["names"]); n = press._held["names"][0][0]; press.empty(); autre = calque("SOLID", "Autre"); autre.name = n; nb = len(C.scene.objects); ok("un calque du même nom n'est pas celui qu'on a copié", press.paste(C) == 0 and len(C.scene.objects) == nb)
