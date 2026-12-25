"""Jeu de dessins : un seul dessin à la fois, pour les calques d'un dossier et pour les dessins d'un calque ; avec des clés, puis avec un os ; dessin renommé, supprimé, déplacé ; défaire ; et le même
fichier dans un Blender nu, scripts interdits. PARTIE = un ou plusieurs cas, séparés par des virgules"""
import sys, os, json, math, subprocess, time, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, apercu_cles as AC, comp, comp_layer, dossiers_lus, export_rive, export_svg, expose, expose_habit, folders, footage, fx, fx_pile, fx_turn, jeu, jeu_dessin as D, jeu_os as S, jeu_vignettes as VI, layers, maille_calque as mc, maille_outil as mo, paint, pixels, planche, planche_traits, planche_vue, precomp, rig, tl_vue, units
C, A, T, ICI = bpy.context, bpy.ops.nemo_kit, units.T(), os.path.dirname(os.path.abspath(__file__))
DOS = OUT + "/jeu"; os.makedirs(DOS, exist_ok=True); cas, R = {}, {}
TEINTES = {"rouge": (1, 0, 0), "vert": (0, 1, 0), "bleu": (0, 0, 1), "jaune": (1, 1, 0), "rose": (1, 0, 1)}
def essai(f): cas[f.__name__] = f; return f
def va(s): import commun; C.window.scene = s; commun.sc = s; globals()["sc"] = s
def tri(): folders.settle(sc); layers.sync_stack(sc); T.refresh_visibility(sc); C.view_layer.update()
def lay(k, nom, x=0, y=0, s=.2):
    bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind=k, color=TEINTES[nom]); o = C.object; o.name = nom; o.location.x += x; o.location.y += y; o.scale = (s, s, 1); return o
def rond(cx, cy, r, n=24): t = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.c_[cx + np.cos(t) * r, cy + np.sin(t) * r]
def dessin(nom, poses, couleur=(1, 1, 0)):
    o = paint.new_layer(C, nom); L = o.data.layers[0]; [L.frames.remove(f) for f in [q.frame_number for q in L.frames]]
    for k, q in poses.items(): trace(o, k, q, couleur)
    anim2d.touch(o)
    if C.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    return o
def trace(o, k, q, couleur=(1, 1, 0)):
    L = o.data.layers[0]; dr = L.frames.new(k).drawing; dr.add_strokes([len(q)]); dr.set_types(type="POLY", indices=[0]); s = dr.strokes[0]; s.material_index, s.cyclic = 0, True
    for p, v in zip(s.points, q): p.position, p.radius, p.opacity, p.vertex_color = (*v, 0), .08, 1, (*couleur, 1)
    dr.tag_positions_changed()
def cles(o, *K):
    for f, n in K: sc.frame_set(f); D.montre(C, o, n) or T.key_if_animated(C, o, jeu.chemin(o), None) or o.keyframe_insert(jeu.chemin(o), frame=f)
    tri()
def vus(L): dg = C.evaluated_depsgraph_get(); return [o.name for o in L if o.visible_get() and not o.evaluated_get(dg).hide_render]
def image(f):
    im = sc.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"; sc.frame_set(f); sc.render.filepath = f"{DOS}/tmp.png"; bpy.ops.render.render(write_still=True); return lu(sc.render.filepath)
def lu(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.array(i.pixels[:]).reshape(-1, 4); bpy.data.images.remove(i); return v[:, :3] * v[:, 3:]
def teintes(v): return sorted(n for n, c in TEINTES.items() if (np.abs(v - c).max(1) < .1).sum() > 20)
def simples(o): return all(d.driver.type == "SUM" or d.driver.is_simple_expression for d in o.animation_data.drivers)
def valides(o): return all(d.is_valid and d.driver.is_valid for d in o.animation_data.drivers)
def cinq(nom="Main"):
    """Cinq dessins de sortes différentes : une forme, un tracé, un texte, un calque dessiné, un dossier"""
    a, b, t = lay("RECT", "rouge", -1), lay("ELLIPSE", "vert", -.5), lay("TEXT", "bleu", 0, s=1); g = dessin("jaune", {0: rond(.6, 0, .25)}); p, q = lay("RECT", "rose", 1), lay("ELLIPSE", "rose", 1, .4)
    sous = folders.new(C, [p, q], "Sous"); c = folders.new(C, [a, b, t, g, sous], nom); tri(); k = precomp.ctl(c); T.pick(C, [k]); return c, k, [a, b, t, g, p, q]
def garde(nom, o, F, L, attendu):
    """Le même fichier, sans le kit et scripts interdits"""
    I = {f: image(f) for f in F}; T.pick(C, []); p = f"{DOS}/{nom}.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); R[nom] = (p, F, I, {f: attendu[f] for f in F}, [x.name for x in L])

@essai
def dossier():
    c, k, L = cinq(); noms = [x.name for x, _o in jeu.membres(dossiers_lus.tree(sc), c)]; avant = {o.name: (o.hide_render, o.hide_viewport, sorted(o.keys())) for o in sc.objects}
    ok("avant : tout se voit", len(vus(L)) == 6, vus(L)); o, dit = D.faire(C, c); tri(); ok("le dossier devient un jeu", o == k and dit is None and D.jeu.noms(k) == noms, (dit, jeu.lu(k), noms))
    ou = {n: [x.name for x in L if x.name == m or m.startswith("Sous") and x.name.startswith("rose")] for n, m in enumerate(noms, 1)}
    ok("un entier natif, un pilote simple par réglage", isinstance(k[jeu.chemin(k)[2:-2]], int) and all(simples(x) for x in L), [type(k[jeu.chemin(k)[2:-2]])])
    for n in range(1, 6): D.montre(C, k, n); C.view_layer.update(); ok(f"dessin {n} seul à se voir", sorted(vus(L)) == sorted(ou[n]), (vus(L), ou[n]))
    K = ((0, 1), (5, 3), (10, 2), (15, 5), (20, 4)); cles(k, *K); fc = T.curves_for(k, jeu.chemin(k))[0]; ok("clés franches", [(p.co.x, p.co.y, p.interpolation) for p in fc.keyframe_points] == [(f, n, "CONSTANT") for f, n in K], [(tuple(p.co), p.interpolation) for p in fc.keyframe_points])
    F = {0: 1, 4: 1, 5: 3, 9: 3, 10: 2, 15: 5, 20: 4, 30: 4}; T.pick(C, []); V, I = {}, {}
    for f, n in F.items(): sc.frame_set(f); V[f] = sorted(vus(L)); I[f] = teintes(image(f))
    ok("le bon dessin à chaque image, dans la vue", V == {f: sorted(ou[n]) for f, n in F.items()}, V); ok("et au rendu", I == {f: sorted({x[:4] if x.startswith("rose") else x for x in ou[n]}) for f, n in F.items()}, I)
    garde("dossier", k, (0, 5, 10, 15, 20), L, V); ok("après l'enregistrement, rien n'a bougé", not any("ak_natif" in x for x in sc.objects) and all(x[jeu.VIEW] == 0 for x in L))
    T.pick(C, []); AC.oublie(); g = AC.carte(sc, C.view_layer, 0, 30, ("vue",)); ok("l'aperçu en mémoire garde une image par dessin", len(set(g.values())) == 5 and len({g[f] for f in range(5)}) == len({g[f] for f in range(5, 10)}) == 1, len(set(g.values())))
    sc.frame_set(5); D.montre(C, k, 1); C.view_layer.update(); AC.oublie(); h = AC.carte(sc, C.view_layer, 0, 30, ("vue",)); ok("et ne refait que ce qui change", {f for f in g if g[f] != h[f]} == set(range(5, 10)) and h[7] == h[2], sorted(f for f in g if g[f] != h[f])); D.montre(C, k, 3); tri()
    # l'œil, la durée, le solo de l'utilisateur
    sc.frame_set(0); X = [o for o in L if o.name in ou[1]]; x = X[0]; x.ak_visible = False; tri(); a = vus(L); X[1].ak_visible = False; tri(); ok("œil fermé sur le dessin montré : il se cache, et rien ne prend sa place", a == [X[1].name] and vus(L) == [], (a, vus(L))); sc.frame_set(5); ok("les autres se montrent toujours", sorted(vus(L)) == sorted(ou[3]), vus(L)); x.ak_visible = X[1].ak_visible = True; tri()
    y = next(o for o in L if o.name == ou[3][0]); y.ak_entree, y.ak_sortie, y.ak_duree = 7, 40, True; tri(); sc.frame_set(5); a = vus(L); sc.frame_set(8); ok("hors de sa durée : rien ; dedans : lui", a == [] and vus(L) == [y.name], (a, vus(L))); y.ak_duree = False; tri()
    sc.frame_set(0); T.pick(C, [y]); C.view_layer.update(); ok("un dessin choisi se voit, en fil de fer, et ne se rend pas", y.select_get() and y.visible_get() and y.display_type == "WIRE" and y.evaluated_get(C.evaluated_depsgraph_get()).hide_render, (y.select_get(), y.visible_get(), y.display_type))
    sc.frame_set(5); ok("à son tour, il reprend son aspect", y.display_type != "WIRE", y.display_type); T.pick(C, []); C.view_layer.update()
    # renommer, déplacer, supprimer
    M = lambda: {f: sorted(vus(L)) for f in F if sc.frame_set(f) is None}; b = next(o for o in L if o.name == "vert"); b.name = "poing"; tri(); ou = {n: ["poing" if x == "vert" else x for x in v] for n, v in ou.items()}
    ok("renommé : le nom suit, l'image ne change pas", "poing" in jeu.noms(k) and M() == {f: sorted(ou[n]) for f, n in F.items()}, (jeu.noms(k), M())); avant_ = M(); L0 = [n[1] for n in dossiers_lus.branch(dossiers_lus.tree(sc), c)]
    folders.put(sc, [L0[-1]], c, L0[0]) if not isinstance(L0[-1], bpy.types.Object) else folders.put(sc, [L0[-1]], c, L0[0]); tri(); ok("changé de place : chaque clé garde son dessin", M() == avant_ and jeu.noms(k)[0] == L0[-1].name, (jeu.noms(k), M(), avant_))
    z = b; n = jeu.noms(k).index("poing"); suivant = jeu.noms(k)[max(0, n - 1)]; L.remove(z); bpy.data.objects.remove(z); tri(); W = M(); ok("supprimé : ses clés montrent le dessin d'avant, les autres n'ont pas bougé", len(jeu.noms(k)) == 4 and all(W[f] == avant_[f] for f in F if F[f] != 4) and W[20] == W[30] == [suivant], (W, jeu.noms(k), suivant))
    q = lay("RECT", "bleu", 0, .5); folders.put(sc, [q], c); tri(); ok("un calque ajouté est un dessin de plus", len(jeu.noms(k)) == 5 and jeu.VIEW in q and all(M()[f] == W[f] for f in F), jeu.noms(k)); folders.put(sc, [q], None); tri(); ok("sorti du dossier, il se voit toujours", jeu.VIEW not in q and q.name in vus([q]) and not (q.animation_data and len(q.animation_data.drivers)), list(q.keys()))
    D.defaire(C, k); tri(); ok("défaire le jeu : tout se voit, plus rien du jeu", len(vus(L)) == len(L) and not any(k_ in x for x in sc.objects for k_ in (jeu.VIEW, jeu.PRINT, jeu.MARK)) and not any(x.animation_data and any(d.data_path.startswith("hide") for d in x.animation_data.drivers) for x in L) and not fx_pile.stack(k), (vus(L), fx_pile.stack(k)))

@essai
def dessine():
    P = {0: rond(-1, 0, .3), 4: rond(0, 0, .3), 9: rond(1, 0, .3)}; o = dessin("main", P); sc.frame_set(4); k, dit = D.faire(C, o); tri(); ok("le calque dessiné devient un jeu, sur le dessin du moment", k == o and jeu.numero(o) == 2 and len(jeu.noms(o)) == 3, (dit, jeu.lu(o)))
    def ou(f): v = image(f); c = [i for i, x in enumerate((-1, 0, 1)) if v.reshape(180, 320, 3)[90, int(160 + (x + .3) * 100) - 3:int(160 + (x + .3) * 100) + 4].max() > .5]; return [i + 1 for i in c]
    K = ((0, 1), (6, 3), (12, 2)); cles(o, *K); F = {0: 1, 5: 1, 6: 3, 11: 3, 12: 2, 30: 2}; V = {f: ou(f) for f in F}; ok("le bon dessin à chaque image", V == {f: [n] for f, n in F.items()}, V); ok("pilotes simples", simples(o) and valides(o))
    garde("dessine", o, (0, 6, 12), [o], {f: ["main"] for f in F}); L = o.data.layers[0]
    trace(o, 14, rond(0, .5, .2)); anim2d.touch(o); C.view_layer.update(); tri(); ok("un dessin de plus : un numéro de plus", len(jeu.noms(o)) == 4 and {f: ou(f) for f in F} == V, jeu.lu(o))
    anim2d.remap(o, {0: 20}); C.view_layer.update(); tri(); ok("une case déplacée : les clés gardent leur dessin", {f: ou(f) for f in F} == V and jeu.numero(o) == 1, ({f: ou(f) for f in F}, jeu.lu(o)))
    planche.rename(o, D.cartes(o)[0], "Poing"); C.view_layer.update(); tri(); ok("renommé", jeu.noms(o)[0] == "Poing" and {f: ou(f) for f in F} == V, jeu.noms(o))
    n = [c.frames[0] for c in D.cartes(o)]; L.frames.remove(9); anim2d.touch(o); C.view_layer.update(); tri(); W = {f: ou(f) for f in F}; ok("un dessin supprimé : les autres n'ont pas bougé", all(W[f] == V[f] for f in (0, 12)) and len(jeu.noms(o)) == 3, (n, W, jeu.lu(o)))
    D.defaire(C, o); tri(); ok("défaire : la tête de lecture choisit de nouveau", fx_turn.NAME not in o.modifiers and jeu.MARK not in o and not fx_pile.stack(o) and ou(4) == [2] and ou(20) == [1], ([m.name for m in o.modifiers], ou(4), ou(20)))

@essai
def os_maillage():
    c, k, L = cinq(); D.faire(C, c); im = footage.add_image(C, ICI + "/maille/cactus.png"); im.scale = (.2, .2, 1); T.pick(C, [im]); A.maille(do="TRACE"); f = mc.Frame(im); h = f.size[1]; w = f.size[0]
    x = mc.add_bones(C, im, [(-1, (w / 2, h * .9), (w / 2, h * .5)), (0, (w / 2, h * .5), (w / 2, h * .1))])[1].id_data; b = x.pose.bones[1]; tri(); K = S.cibles(sc, k); cle = next(q for q in K if q[0].startswith("OS") and q[0].endswith(b.name)); ok("les os se proposent, pas ceux du jeu", len([q for q in K if q[0].startswith("OS")]) == 2, [q[:2] for q in K])
    ok("suivre un os", S.suivre(k, cle[0]) and simples(k), [(d.data_path, d.driver.expression) for d in k.animation_data.drivers])
    for f, a in ((0, -60), (30, 60)): b.rotation_euler.z = math.radians(a); b.keyframe_insert("rotation_euler", index=2, frame=f)
    [setattr(p, "interpolation", "LINEAR") for fc in T.curves_of(x) for p in fc.keyframe_points]; T.pick(C, []); F = list(range(-3, 36, 3)); N, V, V2 = {}, {}, {}
    for f in F: sc.frame_set(f); N[f] = jeu.numero(k); V[f] = sorted(vus(L))
    veut = {f: min(4, max(0, math.floor((min(30, max(0, f)) * 4) / 24 + 1e-4))) + 1 for f in F}; noms = jeu.noms(k); ou = {n: sorted(q.name for q in L if q.name == m or m.startswith("Sous") and q.name.startswith("rose")) for n, m in enumerate(noms, 1)}
    ok("de −60° à 60°, cinq dessins à parts égales", N == veut, (N, veut)); ok("la vue suit", V == {f: ou[n] if f >= 0 else [] for f, n in N.items()}, V); im.ak_visible = False; tri(); I = {f: teintes(image(f)) for f in (0, 9, 15, 21, 30)}; ok("le rendu aussi", I == {f: sorted({q[:4] if q.startswith("rose") else q for q in ou[N[f]]}) for f in I}, I)
    im.ak_visible = True; tri(); garde("os_maillage", k, (0, 9, 15, 21, 30), L, V); b.id_data.animation_data_clear(); k[S.DE], k[S.A] = 90.0, -90.0; k.update_tag(); G = {}
    for a in (-100, -80, 0, 80, 100, 170, 190, 350, 370): b.rotation_euler.z = math.radians(a); C.view_layer.update(); G[a] = jeu.numero(k)
    ok("plage à l'envers, un tour de plus ou de moins", (G[-80], G[0], G[80], G[350], G[370]) == (5, 3, 1, 3, 3), G); b.rotation_euler.z = 0; b.name = "Avant-bras"; C.view_layer.update(); b = x.pose.bones["Avant-bras"]; b.rotation_euler.z = math.radians(80); C.view_layer.update(); ok("os renommé : toujours suivi", jeu.numero(k) == 1 and S.lu(k)[0].startswith("Avant-bras"), (jeu.numero(k), S.lu(k)))
    q = next(o for o in L if o.name == "vert"); L.remove(q); bpy.data.objects.remove(q); tri(); b.rotation_euler.z = math.radians(-89); C.view_layer.update(); ok("un dessin de moins : la plage se repartage", jeu.numero(k) == 4 and len(jeu.noms(k)) == 4, jeu.numero(k))
    S.lacher(k); b.rotation_euler.z = 0; C.view_layer.update(); ok("ne plus suivre : le dessin du moment reste", jeu.numero(k) == 4 and not S.suit(k) and len(vus(L)) >= 1, (jeu.numero(k), vus(L)))

@essai
def os_shapper():
    o = dessin("tete", {0: rond(-1, 0, .3), 4: rond(0, 0, .3), 9: rond(1, 0, .3)}); D.faire(C, o); b = lay("RECT", "vert", 0, -.6, .3); b.name = "bras"; p, q = rig.add_pin(C, b, -.5, 0, 1, key=False), rig.add_pin(C, b, .5, 0, 1, key=False); rig.build(b); tri()
    K = S.cibles(sc, o); pins = [x for x in K if x[0].startswith("PIN")]; ok("les os de Shapper se proposent", len(pins) == 1 and "→" in pins[0][1], [x[:2] for x in K]); S.suivre(o, pins[0][0]); ok("pilotes simples", simples(o), [(d.data_path, d.driver.expression) for d in o.animation_data.drivers]); G = {}
    for a in (-59, -21, -19, 0, 19, 21, 59, 90): r = math.radians(-a); q.location = p.location.x + math.cos(r), p.location.y + math.sin(r), 0; C.view_layer.update(); G[a] = (jeu.numero(o), round(o[jeu.ANGLE], 1))
    ok("le dessin suit l'angle entre deux pins", G == {a: (1 if a < -20 else 2 if a < 20 else 3, a) for a in G}, G)
    b.rotation_euler.z = 0; S.suivre(o, next(x[0] for x in K if x[0].startswith("ROT\nbras"))); H = {}
    for a in (-50, 0, 50): b.rotation_euler.z = math.radians(-a); C.view_layer.update(); H[a] = jeu.numero(o)
    ok("ou la rotation d'un calque, dans le sens de la timeline", H == {-50: 1, 0: 2, 50: 3}, H); b.rotation_euler.z = 0
    for f, a in ((0, 50), (20, -50)): b.rotation_euler.z = math.radians(a); b.keyframe_insert("rotation_euler", index=2, frame=f)
    garde("os_shapper", o, (0, 10, 20), [o], {f: ["tete"] for f in (0, 10, 20)}); sc.frame_set(0); a = jeu.numero(o); sc.frame_set(20); ok("et au fil des images", (a, jeu.numero(o)) == (1, 3), (a, jeu.numero(o))); bpy.data.objects.remove(b); C.view_layer.update(); ok("ce qu'il suivait a disparu : le jeu le dit et tient", S.lu(o)[0] is None and 1 <= jeu.numero(o) <= 3, S.lu(o))

@essai
def imbrique():
    """Une tête à deux vues, dont l'une a une bouche à trois dessins ; et la compo posée ailleurs"""
    m = [lay("RECT", n, x) for n, x in (("rouge", -1), ("vert", -.5), ("bleu", 0))]; bouche = folders.new(C, m, "Bouche"); D.faire(C, bouche); kb = precomp.ctl(bouche); v = lay("ELLIPSE", "rose", 1); tete = folders.new(C, [bouche, v], "Tete"); tri(); kt, dit = D.faire(C, tete); tri()
    L = [*m, v]; noms = jeu.noms(kt); nb, nv = noms.index("Bouche 1") + 1, noms.index("rose") + 1; W = {}
    for t in (nb, nv):
        for n in (1, 3): D.montre(C, kt, t); D.montre(C, kb, n); C.view_layer.update(); W[(t, n)] = vus(L)
    B = jeu.noms(kb); ok("un jeu dans un jeu", W == {(nb, 1): [B[0]], (nb, 3): [B[2]], (nv, 1): ["rose"], (nv, 3): ["rose"]}, W); D.montre(C, kt, nb); cles(kb, (0, 1), (10, 2), (20, 3)); s = sc; img = {f: teintes(image(f)) for f in (0, 10, 20)}; ok("rendu", img == {0: [B[0]], 10: [B[1]], 20: [B[2]]}, img)

@essai
def copie():
    """Un jeu dupliqué est un autre jeu, avec son numéro ; un dessin dupliqué, un dessin de plus"""
    m = [lay("RECT", n, x) for n, x in (("rouge", -1), ("vert", -.5), ("bleu", 0))]; c = folders.new(C, m, "Main"); k, _d = D.faire(C, c); cles(k, (0, 1), (10, 3)); N = jeu.noms(k); sc.frame_set(0); T.pick(C, [k]); A.duplicate(); tri()
    J = jeu.jeux(sc); q = next((x for x in J.values() if x != k), None); L2 = [x for f, x_ in J.items() if x_ == q for x in f.objects if x.type in jeu.DRAWN and x != q]; ok("le dossier dupliqué est un second jeu", len(J) == 2 and len(L2) == 3 and all(jeu.maitres(x) == {q} for x in L2) and all(jeu.maitres(x) == {k} for x in m), (len(J), [(x.name, [y.name for y in jeu.maitres(x)]) for x in (*m, *L2)]))
    D.montre(C, q, 2); tri(); T.pick(C, []); C.view_layer.update(); ok("chacun son numéro", vus(m) == [N[0]] and len(vus(L2)) == 1 and vus(L2)[0].startswith(N[1]) and jeu.numero(k) == 1, (vus(m), vus(L2))); sc.frame_set(10); ok("et ses clés", vus(m) == [N[2]] and vus(L2)[0].startswith(N[2]), (vus(m), vus(L2)))
    y = next(x for x in m if x.name == N[1]); T.pick(C, [y]); A.duplicate(); tri(); T.pick(C, []); C.view_layer.update(); ok("un dessin dupliqué : un de plus, les clés gardent les leurs", len(jeu.noms(k)) == 4 and vus(m) == [N[2]] and len(vus([x for x in sc.objects if jeu.VIEW in x and jeu.maitres(x) == {k}])) == 1, (jeu.noms(k), vus(m)))
    o = dessin("main", {0: rond(-1, 0, .3), 4: rond(0, 0, .3)}); D.faire(C, o); D.montre(C, o, 1); T.pick(C, [o]); A.duplicate(); tri(); z = next(x for x in sc.objects if x.type == "GREASEPENCIL" and x != o); D.montre(C, z, 2); C.view_layer.update(); ok("un calque dessiné aussi", jeu.lu(z) and (jeu.numero(o), jeu.numero(z)) == (1, 2) and {d.driver.variables[0].targets[0].id for d in z.animation_data.drivers if "offset" in d.data_path} == {z}, (jeu.lu(z), [(d.data_path, d.driver.variables[0].targets[0].id.name) for d in z.animation_data.drivers]))

@essai
def posee():
    """Une compo qui contient un jeu, posée deux fois : son numéro exposé, réglé puis animé sur un exemplaire"""
    s0 = sc; B = bpy.data.scenes.new("Perso"); comp.setup(B, 320, 180, 25, 2, (0, 0, 0), "2D", 1); va(B); L = [lay("RECT", n, 0, 0, .3) for n in ("rouge", "vert", "bleu")]; c = folders.new(C, L, "Main"); k, dit = D.faire(C, c); tri(); N = jeu.noms(k)
    e, why = expose.add(B, [(k, jeu.chemin(k), None)], "Main"); ok("le numéro s'expose", e is not None and not why and e.genre == "MENU" and not expose.flat(e), (why, e and e.genre)); va(s0); a, b = comp_layer.place(C, B), comp_layer.place(C, B); a.location.x, b.location.x = -.8, .8; tri(); key = expose.key(B.ak_expose[0])
    cote = lambda f: (lambda v: [teintes(v[:, i].reshape(-1, 4)[:, :3]) for i in (slice(0, 160), slice(160, 320))])(np.dstack([image(f).reshape(180, 320, 3), np.ones((180, 320))])); ok("deux exemplaires, le même dessin", cote(1) == [[N[0]], [N[0]]], cote(1))
    expose_habit.give(b, B.ak_expose[0], 3); C.view_layer.update(); tri(); ok("l'un montre un autre dessin", cote(1) == [[N[0]], [N[2]]] and jeu.numero(k) == 1, (cote(1), jeu.numero(k)))
    for f, n in ((1, 2), (10, 3), (20, 1)): b[key] = n; b.keyframe_insert(expose.path(B.ak_expose[0]), frame=f)
    tri(); V = {f: cote(f) for f in (1, 9, 10, 19, 20)}; ok("des clés sur l'exemplaire, franches", V == {f: [[N[0]], [N[n]]] for f, n in ((1, 1), (9, 1), (10, 2), (19, 2), (20, 0))}, V); ok("la timeline dit le nom du dessin", expose.words(b, expose.path(B.ak_expose[0])) == [(None, N[0])], expose.words(b, expose.path(B.ak_expose[0]))); ok("stable", not comp_layer.settle(sc))
    va(B); cles(k, (1, 1), (10, 2)); va(s0); tri(); V = {f: cote(f) for f in (1, 10)}; ok("des clés dans la compo : l'exemplaire libre les suit, l'autre garde les siennes", V == {1: [[N[0]], [N[1]]], 10: [[N[1]], [N[2]]]}, V); M = [o for o in sc.objects if jeu.VIEW in o]; garde("posee", a, (1, 10, 20), M, {f: sorted(vus(M)) for f in (1, 10, 20) if sc.frame_set(f) is None})
    va(B); y = next(o for o in L if o.name == N[0]); bpy.data.objects.remove(y); tri(); va(s0); tri(); V = {f: cote(f)[0] for f in (1, 10)}; ok("un dessin supprimé dans la compo : ses exemplaires suivent", V == {1: [N[1]], 10: [N[1]]}, V)

@essai
def exports():
    """Ce que le SVG et Rive emportent : le dessin montré, à son image"""
    c, k, L = cinq(); D.faire(C, c); cles(k, (0, 1), (5, 3), (10, 2)); N = jeu.noms(k); nom = lambda q: N[0] if q.startswith("rose") else q; sc.frame_set(5)
    with export_svg.Svg(C, None) as e: e.build(); S_ = {nom(o.name) for o in e.show if o in L}
    ok("SVG : le dessin de cette image, lui seul", S_ == {N[2]}, S_); sc.frame_start, sc.frame_end = 0, 14; e, _n = export_rive.export(C, DOS + "/rive"); P = {o.name: [f for f, on in zip(e.F, e.span[o]) if on] for o in L if o in e.span}
    ok("Rive : chacun à ses images", {nom(n): (F[0], F[-1]) for n, F in P.items() if F} == {N[0]: (0, 4), N[2]: (5, 9), N[1]: (10, 14)}, {n: (F[0], F[-1]) if F else () for n, F in P.items()})

@essai
def trente():
    """Trente dessins, et les vignettes de toutes les sortes de calques"""
    o = dessin("main", {i * 2: rond(-1.3 + .09 * i, 0, .1) for i in range(30)}); D.faire(C, o); tri(); D.montre(C, o, 30); C.view_layer.update(); v = image(3).reshape(180, 320, 3)[90]; x = np.flatnonzero(v.max(1) > .5); ok("trente dessins, le dernier", len(jeu.noms(o)) == 30 and abs(x.mean() - (160 + (-1.3 + .09 * 29) * 100)) < 2, (len(jeu.noms(o)), x.mean()))
    c, k, L = cinq(); im = footage.add_image(C, ICI + "/maille/cactus.png"); im.scale = (.3, .3, 1); folders.put(sc, [im], c); D.faire(C, c); tri(); t = time.time(); W = VI.dessins(k, sc); t1 = time.time() - t; V = {n: S_ for n, S_ in W}
    ok("six vignettes, aucune vide", len(W) == 6 and all(V.values()), {n: [q[0] for q in S_] for n, S_ in W}); box = planche_traits.frame([planche_vue._bounds(S_) for S_ in V.values()]); g = (0, 0, 0, 1); t = time.time(); I = {n: VI.peint(S_, box, 128, g) for n, S_ in V.items()}; t2 = time.time() - t
    ok("chacune a ses couleurs", {n: teintes(I[n].reshape(-1, 4)[:, :3]) for n in V if n in TEINTES} == {n: [n] for n in V if n in TEINTES} and teintes(next(q for n, q in I.items() if n.startswith("Sous")).reshape(-1, 4)[:, :3]) == ["rose"], {n: teintes(q.reshape(-1, 4)[:, :3]) for n, q in I.items()}); ok("lues et peintes vite", t1 < .2 and t2 < .5, (round(t1, 3), round(t2, 3)))
    T.pick(C, []); T.refresh_visibility(sc); C.view_layer.update(); I_ = {i.object.name.split(".")[0] for i in C.evaluated_depsgraph_get().object_instances if i.object.name in {q.name for q in (*L, im)}}; ok("un dessin caché n'est pas calculé", I_ == {"rose"}, I_)
    for i in range(40): folders.put(sc, [q := lay("RECT", "bleu", 0, 0, .1)], c); D_ = q
    tri(); t = time.time(); [jeu.settle(sc) for _i in range(20)]; a = (time.time() - t) / 20; t = time.time(); [tl_vue._numbers(sc) for _i in range(20)]; b = (time.time() - t) / 20; ok("quarante-six calques dans un jeu : la mise à jour reste légère", len(jeu.noms(k)) == 46 and a < .01 and b < .002, (round(a * 1000, 2), round(b * 1000, 2), "ms"))
    pixels.png(DOS + "/vignettes.png", (np.clip(np.hstack([I[n][::-1] for n in V]), 0, 1) * 255).astype(np.uint8))

avant = os.environ.get("PARTIE"); cas = {k: v for k, v in cas.items() if not avant or k in avant.split(",")}
for n, f in cas.items():
    try: compo(320, 180, (0, 0, 0)); sc.render.use_motion_blur = False; sc.frame_end = 60; sc.view_settings.view_transform = "Standard"; f()
    except Exception: traceback.print_exc(); print("RESULTAT ECHEC", n, "montage", flush=True)
nu = f"""import bpy
for n, p, F in {[(n, r[0], r[1]) for n, r in R.items()]!r}:
    bpy.ops.wm.open_mainfile(filepath=p, use_scripts=False); s = next(s for s in bpy.data.scenes if s.name == {sc.name!r}); bpy.context.window.scene = s
    for q in F:
        s.frame_set(q); print('VU', n, q, sorted(o.name for o in s.objects if o.visible_get()), flush=True)
        s.render.filepath = '{DOS}/'+n+'_nu_'+str(q)+'.png'; bpy.ops.render.render(write_still=True, scene=s.name)
"""
env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = DOS + "/vide"; os.makedirs(DOS + "/vide", exist_ok=True); open(DOS + "/nu.py", "w").write(nu)
x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", DOS + "/nu.py"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180 * float(os.environ.get("LENT", 1))); open(DOS + "/nu.log", "w").write(x.stdout + x.stderr)
for n, (p, F, I, att, noms) in R.items():
    e = {q: round(float(np.abs(I[q] - lu(f"{DOS}/{n}_nu_{q}.png")).max(1).mean() * 255), 3) for q in F}; ok(n + " sans le kit, scripts interdits : mêmes images", max(e.values()) < .05 and len({I[q].tobytes() for q in F}) == len(F), (e, "différentes entre elles", len({I[q].tobytes() for q in F})))
    V = {int(l.split()[2]): sorted(o for o in eval(l.split(" ", 3)[3]) if o in noms) for l in x.stdout.splitlines() if l.startswith(f"VU {n} ")}; ok(n + " sans le kit : le bon dessin dans la vue", V == att, (V, att))
if "dossier" in R:                                      # rouvert avec le kit : la main lui revient
    bpy.ops.wm.open_mainfile(filepath=R["dossier"][0]); s = bpy.context.scene; tl_vue._opened(); k = next(o for o in s.objects if jeu.MARK in o); L = [o for o in s.objects if jeu.VIEW in o]; V = {}
    for f in R["dossier"][1]: s.frame_set(f); V[f] = sorted(o.name for o in L if o.visible_get())
    ok("rouvert avec le kit : le bon dessin, sans pilote de trop", V == R["dossier"][3] and not any("ak_natif" in o for o in s.objects), V); units.T().pick(bpy.context, [k]); folders.settle(s); ok("et rien à refaire", not jeu.settle(s))
print("FIN")
