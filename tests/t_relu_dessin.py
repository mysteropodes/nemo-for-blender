"""Défauts trouvés en relisant la 0.8.5, partie 8 : le dessin 2D, le rig et le maillage d'une image"""
import math, os, sys, types; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import anim2d, brosse_trait as bt, brosses as br, brosses_atelier, bucket, cadence, cases, encres, expose, expose_habit, footage, fx, fx_pile, maille_calque as mc, maille_outil as mo, paint, pelure_calage, pelure_volet, pinceau_fond as pf, planche, rig, strokes2d as st, tween, tween_lu, units
from bl_ext.user_default.nemo_kit.reperes import ROT
T = units.T(); A = bpy.ops.nemo_kit; D = bpy.data; C = bpy.context; ICI = os.path.dirname(__file__)
def seul(*L): T.pick(C, list(L)); C.view_layer.update()
def trait(dr, h=0.0, n=10):
    dr.add_strokes([n]); s = dr.strokes[-1]
    for i, p in enumerate(s.points): p.position, p.radius, p.opacity = (i / 9 - .5, h + i / 40, 0), .03, 1
    dr.tag_positions_changed(); return s
def neuf(P, nom="Dessin"):
    for q in [q for q in C.scene.objects if q.type == "GREASEPENCIL"]: D.objects.remove(q)
    o = paint.new_layer(C, nom); o.name = nom; lay = o.data.layers[0]; [lay.frames.remove(f) for f in [q.frame_number for q in lay.frames]]
    for k, h in P.items(): trait(lay.frames.new(k).drawing, h)
    seul(o); return o
def traits(o, l, f): d = bucket.shown(o.data.layers[l], f); return len(d.strokes) if d else 0
compo(480, 270); C.scene.ak_2d = True; C.scene.frame_end = 100

# ---- 1. « Dessin au curseur » suit ses dessins quand on insère ou qu'on tient des images
o = neuf({10: 0, 20: 1, 30: 2}); i = fx.add(C, o, "turn"); bornes = lambda: (o[f"fx{i}_a"], o[f"fx{i}_b"]); C.scene.frame_set(22); A.frames(do="INSERT"); ks = sorted(anim2d.keys(o)); un = bornes(); anim2d.shift(o, 0, 5); ok("insérer des images : le curseur garde son premier et son dernier dessin", un == (ks[0], ks[-1]) == (10, 31) and bornes() == (15, 36), (ks, un, bornes()))

# ---- 2. les brosses
br.pick(list(bt.MODELES)[0]); w = br.held(); w.fin = 77; n = br.save("Essai perso"); br.pick(list(bt.MODELES)[0]); w.debut = 55; m = br.save("Essai perso"); ok("garder une brosse sous un nom pris n'écrase pas l'autre", n == "Essai perso" and m != n and br.every()[n]["fin"] == 77 and br.every()[m]["debut"] == 55, (n, m)); w.debut = 12; ok("la garder encore sous le sien la met à jour", br.save(m) == m and br.every()[m]["debut"] == 12); br.drop(n); br.drop(m)
br.pick(list(bt.MODELES)[0]); w.debut = w.fin = 60; o = neuf({1: 0}); d = o.data.layers[0].frames[0].drawing; g = types.SimpleNamespace(P=[(100, 100)], F=[1.0], H=[0.0], kind="DRAW", wide=1.0, r=10, home=lambda q: np.asarray(q) / 100)
br.Trait(types.SimpleNamespace(color=(1, 1, 1), strength=1)).write(d, 1, g, True); r = max(p.radius for s in list(d.strokes)[1:] for p in s.points); ok("un simple point garde toute son épaisseur", r > 5, r); br.pick(br.PLAIN)

# ---- 3. les intervalles
o = neuf({0: 0, 6: 1, 12: 2, 18: 0}); F = [0, 6, 12, 18]; q = {"step": 1, "live": True, "curve": (0, 0, 1, 1), "arc": 0.0, "sig": 0, "pts": None}
for k, e in zip(F, F[1:]): tween.compute(o, k, e, dict(q))
C.scene.frame_set(1); cases.span = ("Dessin",), 1, 17; A.frames(do="UNTWEEN"); cases.span = None; ok("effacer les intervalles : tous ceux des images choisies", sorted(anim2d.keys(o)) == F, sorted(anim2d.keys(o)))
o = neuf({0: 0, 4: 1}); tween.compute(o, 0, 4, {**q, "step": 9}); ok("un pas plus long que l'intervalle : rien à refaire sans fin", tween.check(o) == 0 and tween.check(o) == 0); tween_lu.write(o, 0, {**tween_lu.read(o, 0), "step": 2, "sig": 0}); ok("et un pas normal se calcule toujours", tween.check(o) == 1 and 2 in anim2d.keys(o), sorted(anim2d.keys(o)))

# ---- 4. le pinceau de remplissage, puis annuler : ses réglages ne sont que sur la compo, qui les perd
o = neuf({0: 0}); bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); B = C.window_manager.ak_brosse; B.taille, B.force = 12, 100; pf.paints(C).color = (.1, .2, .8); pf.swap(C); del C.scene[pf.KEEP]; pf.swap(C)
ok("annuler après le pinceau de remplissage : le trait retrouve sa taille et sa couleur", (B.taille, B.force) == (12, 100) and proche(pf.paints(C).color, (.1, .2, .8), .01), (B.taille, tuple(pf.paints(C).color)))

# ---- 5. dessiner hors de la vue caméra
bpy.ops.object.mode_set(mode="OBJECT"); C.scene.frame_set(8); C.scene.tool_settings.use_keyframe_insert_auto = True; dit, vu = [], st.frame; st.frame = lambda c: None; c = types.SimpleNamespace(object=o, scene=C.scene, region_data=None, workspace=C.workspace, mode="PAINT_GREASE_PENCIL"); outil = st.tool; st.tool = lambda c: "BRUSH"
r = st.AK_OT_stroke.invoke(types.SimpleNamespace(report=lambda *a: dit.append(a)), c, None); st.frame, st.tool = vu, outil; ok("hors de la caméra : le dessin tenu reste, et c'est dit", r == {"CANCELLED"} and dit and list(anim2d.keys(o)) == [0], (r, dit, list(anim2d.keys(o))))

# ---- 6. changer de cadence quand deux dessins tombent sur la même image d'un sous-calque
cadence.set_fps(C.scene, 25); C.scene.frame_start = 0; o = neuf({0: 0, 9: 1, 10: 2, 20: 0}); y = o.data.layers.new("Autre"); [trait(y.frames.new(f).drawing) for f in (0, 10)]; encres.ink(o.data, {10: 2, 20: 3}); cadence.set_fps(C.scene, 12); ks = sorted(anim2d.keys(o)); I = encres.inks(o.data); ok("les couleurs des dessins restent sur les leurs", I == {5: 2, 10: 3}, (ks, I)); cadence.set_fps(C.scene, 25)

# ---- 7. un pot qui ne trouve rien, un sous-calque masqué, la pelure
o = neuf({10: 0}); C.scene.frame_set(3); r = bucket.pour(C, o, (.1, .1)); ok("le pot sans rien à remplir n'ajoute pas de dessin", not r[0] and [f.frame_number for f in o.data.layers[0].frames] == [10], (r, [f.frame_number for f in o.data.layers[0].frames]))
o = neuf({0: 0}, "Source"); y = o.data.layers.new("Brouillon"); d = y.frames.new(0).drawing; trait(d, .2); trait(d, .3); y.hide = True; q = paint.new_layer(C, "But"); q.name = "But"; planche.put(q, 0, o, planche.cards(o)[0]); ok("poser un dessin ailleurs laisse le brouillon masqué", sum(traits(q, l, 0) for l in range(len(q.data.layers))) == 1, [traits(q, l, 0) for l in range(len(q.data.layers))])
s = C.scene; s.ak_onion, s.ak_onion_hand = False, False; was = pelure_volet.etat(s); s.ak_onion = True; s.ak_calage = (30, 0); change = s.ak_onion_hand; s.ak_calage = (0, 0); pelure_volet.rend(s, was); ok("caler la pelure puis Échap : elle redevient comme avant", change and not s.ak_onion and not s.ak_onion_hand, (change, s.ak_onion, s.ak_onion_hand))

# ---- 8. un angle exposé se borne en degrés
compo(); A.add_layer(kind="SOLID", color=(1, 0, 0)); o = C.object; e, w = expose.add(C.scene, [(o, ROT, None)], "Angle"); e.borne, e.bas, e.haut = True, 0, 90; d = expose_habit._ui(e, C.scene, 0.0); ok("les limites d'un angle exposé", abs(d["max"] - math.pi / 2) < 1e-6 and d["subtype"] == "ANGLE", d["max"])

# ---- 9. renommer un calque qui a des nuls suiveurs
compo(); A.add_layer(kind="RECT", color=(1, 0, 0)); o = C.object; o.name = "Forme"; [rig.add_pin(C, o, x, 0, 1, key=False) for x in (-1, 1)]; n = rig.add_null(C, o, .5, .5); C.view_layer.update(); nb = len(D.objects); o.name = "Autre nom"; m = rig.add_null(C, o, -.5, .5); C.view_layer.update()
cible = {q.constraints[rig.MOD].target for q in (n, m)}; ok("renommer la forme garde ses nuls accrochés", cible == {o["ak_suiveur"]} and len(D.objects) == nb + 1, (cible, len(D.objects) - nb)); p = lambda q: q.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation; ok("et chacun à son point", (p(n) - Vector((.5, .5, p(n).z))).length < 1e-3 and (p(m) - Vector((-.5, .5, p(m).z))).length < 1e-3, (p(n), p(m)))

# ---- 10. le maillage d'une image
compo(640, 800); o = footage.add_image(C, os.path.join(ICI, "maille", "cactus.png")); seul(o); A.maille(do="TRACE"); P = np.array([v.co[:2] for v in o.data.vertices]); lo, hi = P.min(0), P.max(0); h = hi[1] - lo[1]; V = lambda y: Vector(((lo[0] + hi[0]) / 2, lo[1] + h * y, 0)); q = o.ak_maille
poids = lambda: {(v.index, g.group): round(g.weight, 3) for v in o.data.vertices for g in v.groups}
q.souple = 1.0; mo.typed(C, "CHAIN"); [mo.add(C, o, V(y)) for y in (.05, .5, .95)]; a = poids(); mc.weigh(o, q.souple); b = poids(); mc.weigh(o, .1); ok("poser un os suit « Souplesse »", a == b and poids() != b, sum(a.get(k) != b.get(k) for k in {*a, *b}))
co = lambda: np.array([v.co[:2] for v in o.data.vertices]); base = co(); q.large = .1; v = o.data.vertices[0]; v.co.x += 1; large = co(); q.large = .12; c = co(); ok("bouger « Élargir » garde un point retouché", abs(c[0][0] - large[0][0]) < .5 and abs(c[0][0] - base[0][0]) > .5, (base[0][0], large[0][0], c[0][0])); q.large = 0; c = co(); ok("et le retour à 0 aussi, les autres à leur place", abs(c[0][0] - base[0][0] - 1) < 1e-4 and np.abs(c[1:] - base[1:]).max() < 1e-4, c[0][0] - base[0][0])
q.large = .1; seul(o); bpy.ops.object.mode_set(mode="EDIT"); import bmesh; bm = bmesh.from_edit_mesh(o.data); n = len(bm.verts); bmesh.ops.subdivide_edges(bm, edges=[next(e for e in bm.edges)], cuts=1); bmesh.update_edit_mesh(o.data); bpy.ops.object.mode_set(mode="OBJECT"); q.large = 0; c = co(); ok("un point ajouté reste", len(c) == n + 1 and np.abs(c[:len(base)] - np.r_[base[:1] + (1, 0), base[1:]]).max() < 1e-3, (len(c), n))
bpy.ops.object.mode_set(mode="EDIT"); q.large = .2; q.souple = .3; ok("régler pendant qu'on retouche les points", o.mode == "EDIT"); bpy.ops.object.mode_set(mode="OBJECT"); ok("et l'élargissement est là", np.ptp(co()[:, 0]) > np.ptp(c[:, 0]) + .01, (np.ptp(co()[:, 0]), np.ptp(c[:, 0])))

# ---- la brosse suit la personne : ouvrir un autre fichier garde ses réglages changés
br.load(); br.pick(list(bt.MODELES)[1]); w = br.held(); nom, w.fin, w.seche = w.nom, 63, 41; F = os.path.join(OUT, "autre.blend"); bpy.ops.wm.save_as_mainfile(filepath=F)
bpy.ops.wm.open_mainfile(filepath=F); w = br.held(); ok("un autre fichier ouvert : la brosse garde ses réglages", (w.nom, w.fin, w.seche) == (nom, 63, 41) and br.changed(), (w.nom, w.fin, w.seche))
br.pick(nom); bpy.ops.wm.open_mainfile(filepath=F); w = br.held(); ok("reprise telle quelle, elle revient au modèle", w.nom == nom and not br.changed(), (w.nom, w.fin))
br.pick(br.PLAIN); bpy.ops.wm.open_mainfile(filepath=F); ok("le pinceau simple reste le pinceau simple", br.held().nom == br.PLAIN)

# ---- et fermer Blender aussi : un autre Blender change la brosse et se ferme, celui-ci la relit
import subprocess
br.pick(nom); code = "from bl_ext.user_default.nemo_kit import brosses as b; b.load(); w = b.held(); w.fin, w.seche = 57, 33"
r = subprocess.run([bpy.app.binary_path, "-b", "--python-expr", code], capture_output=True, text=True, timeout=120); br.load(); w = br.held(); ok("Blender fermé puis rouvert : la brosse garde ses réglages", (w.nom, w.fin, w.seche) == (nom, 57, 33), (w.nom, w.fin, w.seche, r.stderr[-300:])); br.pick(br.PLAIN)
