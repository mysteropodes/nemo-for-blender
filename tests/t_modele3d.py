"""Un modèle 3D dans une compo : les trois formats se lisent, rien d'autre n'arrive dans le projet, il se place, s'éclaire, s'efface, se fond, se copie, joue son animation à l'heure de son calque, et se rend pareil sans le kit"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from commun import *
import commun, modeles_essai as E
from bl_ext.user_default.nemo_kit import ambiance as A, cadence, comp, comp_layer, decor_marques, film_marques, fusion_ordre, matiere3d, mattes, modele3d as M, modele3d_copie as K, modele3d_temps as P, modele3d_veille as V, ombres, precomp, remap, units
C, D, N, T = bpy.context, bpy.data, bpy.ops.nemo_kit, units.T(); partie = os.environ.get("PARTIE", ""); f = lambda n: os.path.join(OUT, n)
def prend(*q): T.pick(C, q); C.view_layer.update()
def pixels(nom, image=1, s=None):
    commun.sc = s or sc; commun.sc.eevee.taa_render_samples = 4; rendu(nom, image); i = D.images.load(f(nom + ".png"), check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); D.images.remove(i); return np.round(a.reshape(h, w, 4)[::-1] * 255)
def ecart(a, b): return int((np.abs(a - b).max(axis=2) > 3).sum())
def haut(o, image): sc.frame_set(image); return round(o.evaluated_get(C.evaluated_depsgraph_get()).dimensions.y, 2)
compo(240, 135, (.1, 0, 0)); sc.frame_end = 60
if partie in {"", "1"}: E.objets(OUT)
if partie in {"", "2", "3"}: E.plie(OUT)
fond = (89, 0, 0)

if partie in {"", "1"}:
    # les trois formats
    N.add_layer(kind="SOLID", color=(.2, .5, .8)); plat = C.object; plat.scale = .2, .2, 1; plat.location = -.9, .5, 0; comp.deepen(sc); seul = pixels("seul"); avant = {k: len(getattr(D, k)) for k in ("scenes", "cameras", "lights")}
    for e in ("glb", "fbx", "obj"):
        ok(f".{e} : importé", N.modele3d(filepath=f("objets." + e)) == {"FINISHED"}); o = next(o for o in sc.objects if decor_marques.modele(o)); C.view_layer.update()
        ok(f".{e} : un seul calque, 3D, au milieu, à 100 %", len(M.modeles(sc)) == 1 and o.get("ak_calque") and units.is_3d(o) and tuple(o.scale) == (1, 1, 1) and o.name.startswith("objets") and o == C.object, o.name); d = o.dimensions
        ok(f".{e} : il tient dans la compo", abs(d.x - 2.4 * M.PART) < .02 and d.y < 1.35, tuple(round(v, 2) for v in d)); ok(f".{e} : ses matières, dans son ordre", sorted(m.material.name.split(".")[0] for m in o.material_slots) == ["Image", "Or", "Rouge"])
        ok(f".{e} : ni caméra, ni lampe, ni scène de plus", all(len(getattr(D, k)) == n + (k == "cameras") * 0 for k, n in avant.items()) and sc.camera == comp.comp_camera(sc), {k: len(getattr(D, k)) for k in avant}); a = pixels("format_" + e); ici = lambda x, y=0: tuple(int(v) for v in a[int(67 - y * 100), int(120 + x * 100), :3])
        r, m1, m2 = ici(-.54), ici(.45), ici(.63); ok(f".{e} : le cube rouge à gauche, l'image à droite et dans le bon sens", r[0] > 2 * r[1] + 20 and m1[0] > 2 * m1[2] and m2[2] > 2 * m2[0], (r, m1, m2))
        ok(f".{e} : les calques à plat et le fond gardent leur couleur", np.abs(a[8:26, 21:39, :3] - seul[8:26, 21:39, :3]).max() <= 1 and proche(ici(1.1, -.6), tuple(seul[127, 230, :3]), 1), ici(1.1, -.6))
        if e != "obj": D.objects.remove(o); V.accorde(sc); V.menage(); ok(f".{e} : effacé, il ne laisse rien", not [c for c in D.collections if decor_marques.MODELE in c] and not [q for q in D.objects if q.type == "MESH" and q != plat], [q.name for q in D.objects])
    n = len(D.scenes), len(D.collections), len(D.objects); E.deux_scenes(OUT); c, _ips = M.lis(f("deux.glb"), sc); ok("un .glb de deux scènes : la principale seule, sans scène ni dossier de trop", "Cube montré" in c.objects and not [q for q in D.objects if q.name.startswith("Boule")] and (len(D.scenes), len(D.collections) - 1, len(D.objects) - len(c.objects)) == n and not c.children, ([q.name for q in c.objects], n, len(D.scenes), len(D.collections), len(D.objects))); K.jette(list(c.objects)); D.collections.remove(c)
    ok("une ambiance l'éclaire, une seule", len([q for q in sc.objects if A.est(q)]) == 1 and not ombres.inutiles(sc) and fusion_ordre.plain(sc)); amb = A.du(sc)
    # l'ambiance
    amb.hide_render = True; b = pixels("sans"); ok("son œil éteint : le modèle est noir", b[67, 66, :3].max() < 40, b[67, 66]); amb.hide_render = False
    amb["ak_ambiance_tour"] = 180.0; amb.update_tag(); ok("elle tourne", ecart(pixels("tour"), a) > 100); amb["ak_ambiance_tour"] = 0.0
    amb["ak_intensite"] = 0.0; amb.keyframe_insert('["ak_intensite"]', frame=1); amb["ak_intensite"] = 100.0; amb.keyframe_insert('["ak_intensite"]', frame=20); ok("son intensité prend des clés", pixels("cle1", 1)[67, 66, 0] < 40 and abs(pixels("cle20", 20)[67, 66, 0] - a[67, 66, 0]) <= 2); amb.animation_data_clear(); amb["ak_intensite"] = 100.0
    amb.ak_ambiance_montre = True; b = pixels("montre"); ok("« Montrer l'image » : elle remplace le fond", ecart(b, a) > 5000 and not fusion_ordre.plain(sc)); amb.ak_ambiance_montre = False; ok("et revient", ecart(pixels("cachee"), a) == 0)
    ok("la couleur de fond se lit et se règle toujours", proche(comp.get_background(sc), (.1, 0, 0), .001)); ok("une autre ambiance prend la place de la première", N.ambiance(nom="sunset") == {"FINISHED"} and A.du(sc) == amb and ecart(pixels("couchant"), a) > 200); N.ambiance(nom=A.PRETES[0][0])
    prend(o); ok("remplacé par un autre fichier : même calque, même place", (setattr(o, "location", (.2, .1, 0)), N.replace(filepath=f("objets.glb")))[1] == {"FINISHED"} and abs(o.location.x - .2) < 1e-6 and len(o.material_slots) == 3 and len([c for c in D.collections if decor_marques.MODELE in c]) == 1); o.location = 0, 0, 0
    # opacité, matière, mode de fusion
    a = pixels("plein"); T.prepare_opacity(o); ok("l'opacité à 100 % ne change rien", ecart(pixels("op100"), a) < 40, ecart(pixels("op100"), a)); o["ak_opacite"] = 50.0; V.accorde(sc); o.update_tag(); b = pixels("op50"); lin = lambda v: ((v / 255 + .055) / 1.055) ** 2.4; v = lin(b[67, 66, 0]); w = (lin(a[67, 66, 0]) + .1) / 2; ok("à 50 %, à moitié", abs(v - w) < .03, (v, w)); o["ak_opacite"] = 100.0
    prend(o); N.matiere(do="ASPECT", cle="neon"); ok("un aspect sur tout le modèle", ecart(pixels("aspect"), a) > 500); N.matiere(do="ORIGINE"); V.accorde(sc); ok("et sa matière revient", ecart(pixels("origine"), a) < 40)
    plat.scale = .9, .9, 1; plat.location = 0, 0, -1; a = pixels("normal"); prend(o); N.set_mode(mode="MULTIPLY"); b = pixels("produit"); v, w = [lin(x) for x in b[67, 120, :3]], [lin(x) * lin(y) for x, y in zip(a[67, 120, :3], a[30, 40, :3])]; ok("mode de fusion Produit", all(abs(x - y) < .03 for x, y in zip(v, w)), (v, w)); N.set_mode(mode="NORMAL"); ok("Normal : comme avant", ecart(pixels("normal2"), a) < 40)
    N.duplicate(); c = C.object; V.accorde(sc); ok("sa copie a ses matières à elle", c != o and decor_marques.modele(c) and {s.material for s in c.material_slots}.isdisjoint({s.material for s in o.material_slots}) and K.dossier(c) == K.dossier(o)); D.objects.remove(c)
    ok("un cache est refusé, avec la marche à suivre", "précomposer" in mattes.give(C, o, plat) and "précomposer" in mattes.give(C, plat, o))
    # tout retirer
    D.objects.remove(o); D.objects.remove(amb); V.accorde(sc); V.menage(); plat.scale = .2, .2, 1; plat.location = -.9, .5, 0; ok("tout effacé : le fond n'a plus aucun de nos nœuds", not [n for n in sc.world.node_tree.nodes if n.name.startswith(A.TAG)] and not [m for m in D.materials if matiere3d.RECETTE in m]); b = pixels("retour"); ok("et l'image du début, au pixel près", ecart(b, seul) == 0, ecart(b, seul))

if partie in {"", "2"}:
    # l'animation
    N.modele3d(filepath=f("plie.glb")); o = next(M.modeles(sc).__iter__()); V.accorde(sc); L = P.clips(K.dossier(o)); ok("ses deux animations, la première joue", list(L) == ["Plie", "Tourne"] and o[P.CLIP] == "Plie", L); h0, tour = haut(o, 0), round((L["Plie"][1] - L["Plie"][0]))
    ok("elle joue depuis le début du calque, et recommence", tour == 25 and haut(o, 12) < .7 * h0 and haut(o, 25) == h0 and haut(o, 37) == haut(o, 12), [haut(o, i) for i in (0, 12, 25, 37)]); bas = haut(o, 12)
    a = pixels("plie0", 0); b = pixels("plie12", 12); ok("et cela se voit au rendu", ecart(a, b) > 300)
    o.ak_m3d_boucle = False; ok("sans boucle, elle garde sa dernière pose", haut(o, 37) == h0 and haut(o, 12) == bas); o.ak_m3d_boucle = True; o.ak_m3d_vitesse = 200; ok("deux fois plus vite", abs(haut(o, 6) - bas) < .03, (haut(o, 6), bas)); o.ak_m3d_vitesse = 100
    o.ak_m3d_anim = "Tourne"; ok("l'autre animation", haut(o, 12) == h0); o.ak_m3d_anim = "Plie"; ok("et la première", haut(o, 12) == bas)
    prend(o); N.duplicate(); c = C.object; remap.shift([c], 12); V.accorde(sc); ok("une copie décalée dans le temps a son animation à elle", haut(c, 24) == bas and haut(o, 24) != bas and haut(o, 12) == bas and haut(c, 12) == h0, [haut(q, i) for q in (o, c) for i in (12, 24)]); D.objects.remove(c); V.accorde(sc); V.menage(); ok("effacée, son dossier part avec elle", len([x for x in D.collections if decor_marques.MODELE in x]) == 1)
    cadence.set_fps(sc, 50); ok("la compo passe à 50 images par seconde : même vitesse", abs(haut(o, 24) - bas) < .03 and haut(o, 50) == h0, [haut(o, i) for i in (24, 50)]); cadence.set_fps(sc, 25); ok("et revient", haut(o, 12) == bas)
    N.modele3d(filepath=f("plie.fbx")); q = C.object; ok(".fbx : la même animation, à la même vitesse", P.DEBUT in q and any(abs(haut(q, i) / haut(q, 0) - bas / h0) < .03 for i in (12, 13)), (P.clips(K.dossier(q)), [haut(q, i) for i in (0, 12, 13, 25)])); D.objects.remove(q); V.accorde(sc); V.menage()
    prend(o); N.folder(do="NEW", name="Doss"); k = next(c for c in D.collections if c.name.startswith("Doss"))["ak_ctl"]; a = pixels("doss100", 0); T.prepare_opacity(k); k["ak_opacite"] = 0.0; k.update_tag(); precomp.settle(sc); V.accorde(sc); b = pixels("doss0", 0); ok("l'opacité de son dossier l'efface", b[67, 120, 1] < 5 < a[67, 120, 1], (b[67, 120], a[67, 120]))

if partie in {"", "3"}:
    # posé dans une autre compo, et sans le kit
    N.modele3d(filepath=f("plie.glb")); o = M.modeles(sc)[0]; N.add_layer(kind="SOLID", color=(.2, .5, .8)); plat = C.object; plat.scale = .2, .2, 1; plat.location = -.9, .5, 0; a = pixels("origine12", 12)
    h = D.scenes.new("Hote"); C.window.scene = h; comp.setup(h, 240, 135, 25, 4, (0, .1, 0), "2D"); k = comp_layer.place(C, sc, frame=30); V.accorde(h); comp_layer.settle(h); ok("posée, sa compo se montre par sa caméra", film_marques.FILM in k); ok("la compo de départ n'a pas bougé", not comp_layer.settle(h) and P.signe(o, sc) == K.dossier(o)[P.SIGNE])
    b = pixels("pose42", 42, h); tube = (np.abs(a[..., :3] - a[2, 230, :3]).max(axis=2) > 12) & (np.abs(b[..., :3] - b[2, 230, :3]).max(axis=2) > 12); tube[:36] = False; tube = np.all([np.roll(tube, (i, j), (0, 1)) for i in range(-3, 4) for j in range(-3, 4)], axis=0); ok("à l'image 42, elle montre son image 12, éclairée pareil", np.abs(a[tube] - b[tube]).max() <= 3 and tube.sum() > 80, (np.abs(a[tube] - b[tube]).max(), int(tube.sum())))
    r = next(x for x in h.objects if decor_marques.modele(x))
    for q in T.curves_for(k, '["ak_remap"]'):
        P0 = q.keyframe_points; P0[0].co = 30, 1; P0[1].co = 55, 0; q.extrapolation = "CONSTANT"; q.update()
    comp_layer.settle(h); V.accorde(h); C.view_layer.update(); sommet = lambda g: int(np.argwhere((np.abs((q := pixels(f"envers{g}", g, h))[36:, :, :3] - q[2, 230, :3]).max(axis=2) > 40).any(axis=1))[0, 0]); lu, fin = sommet(43), sommet(55); ok("lue à l'envers, l'animation du modèle suit", lu > fin + 20, (lu, fin))
    C.window.scene = sc; V.accorde(sc); sc.frame_set(12); a = pixels("avec", 12); sc.render.filepath = f("rien.png"); bpy.ops.wm.save_as_mainfile(filepath=f("modele.blend"), copy=True)
    import subprocess; code = f"import bpy; s=bpy.data.scenes['{sc.name}']; bpy.context.window.scene=s; s.frame_set(12); s.render.filepath=r'{f('sans_kit.png')}'; bpy.ops.render.render(write_still=True)"
    subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", f("modele.blend"), "--python-expr", code], env={**{q: v for q, v in os.environ.items() if q != "BLENDER_USER_RESOURCES"}, "BLENDER_USER_RESOURCES": f("vierge")}, stdout=subprocess.DEVNULL, timeout=120)
    i = D.images.load(f("sans_kit.png")); i.colorspace_settings.name = "Non-Color"; b = np.round(np.array(i.pixels[:]).reshape(135, 240, 4)[::-1] * 255); ok("enregistré, il se rend pareil sans le kit", ecart(a, b) == 0, ecart(a, b))
