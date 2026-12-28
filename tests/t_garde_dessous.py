"""Garder la transparence du dessous : au rendu, avec un mode, sur un dossier, dans une précompo, sans l'extension ; puis retrouver le média d'un calque dans le projet"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
from bl_ext.user_default.nemo_kit import fusion_modes as FM, fusion_ordre as FO, garde_dessous as G, projet_ligne as V, projet_lu as P, projet_range as R, units, dossier
C, NK, T, D = bpy.context, bpy.ops.nemo_kit, units.T(), OUT + "/src/"; os.makedirs(D, exist_ok=True)
def sel(*L):
    for x in C.scene.objects: x.select_set(x in L)
    C.view_layer.objects.active = L[-1]; C.view_layer.update()
def forme(nom, coul, x, e, kind="RECT"):
    NK.add_layer(kind=kind, color=coul); o = C.object; o.name = nom; o.location.x, o.scale = x, (e, e, 1); C.view_layer.update(); return o
# la formule, en nombres : la transparence du dessous ne bouge pas, la couleur se mélange selon celle du calque
r, a = FM.run("NORMAL+", [.2, .1, 0], .5, [0, .4, 0], .5, [0, 0, 0]); ok("formule : la transparence du dessous reste", abs(a - .5) < 1e-6 and r[1] > .1 and r[0] < .2, (r, a))
ok("formule : rien dessous, rien du tout", FM.run("MULTIPLY+", [0, 0, 0], 0.0, [.4, .4, .4], 1.0, [0, 0, 0])[1] == 0.0)
compo(); s = bpy.context.scene; s.render.film_transparent = True
bas, haut = forme("Bas", (1, 0, 0), 0, .4), forme("Haut", (0, 0, 1), 1.0, .4); m = haut.active_material
f = rendu("sans"); L = [(x, 135) for x in range(0, 480, 6)]; est = lambda p, q: p[3] > 250 and max(abs(u - v) for u, v in zip(p, q)) < 3
sur, hors = [q for q in L if est(f(*q), (0, 0, 255))], None; seul = [q for q in L if est(f(*q), (255, 0, 0))]; ok("deux rectangles qui se croisent", sur and seul, (len(sur), len(seul)))
bas.ak_visible = False; T.refresh_visibility(s); f = rendu("haut"); bas.ak_visible = True; haut.ak_visible = False; T.refresh_visibility(s); g = rendu("bas"); haut.ak_visible = True; T.refresh_visibility(s)
croix = [q for q in sur if g(*q)[3] > 250]; hors = [q for q in sur if g(*q)[3] < 3]; ok("une part sur l'autre, une part dans le vide", croix and hors, (len(croix), len(hors)))
sel(haut); ok("la commande", NK.keep_alpha() == {"FINISHED"} and G.on(m) and FO.special(haut) == "NORMAL+" and G.nom(m).endswith("T"), FO.special(haut))
f = rendu("garde"); ok("visible sur l'autre, absent dans le vide", all(est(f(*q), (0, 0, 255)) for q in croix) and all(f(*q)[3] < 3 for q in hors) and all(est(f(*q), (255, 0, 0)) for q in seul), ([f(*q) for q in croix[:2]], [f(*q) for q in hors[:2]]))
m.ak_mode = "ADD"; ok("un mode choisi ensuite : les deux ensemble", FO.special(haut) == "ADD+"); f = rendu("add"); ok("Addition, seulement sur le dessous", all(est(f(*q), (255, 0, 255)) for q in croix) and all(f(*q)[3] < 3 for q in hors), ([f(*q) for q in croix[:2]], [f(*q) for q in hors[:2]]))
m.ak_mode = "NORMAL"; ok("retour à Normal : la transparence reste gardée", FO.special(haut) == "NORMAL+")
bpy.ops.wm.save_as_mainfile(filepath=D + "garde.blend"); bpy.ops.wm.open_mainfile(filepath=D + "garde.blend"); import commun; s, haut, bas = bpy.context.scene, bpy.data.objects["Haut"], bpy.data.objects["Bas"]
commun.sc = s; f = rendu("relu"); ok("projet rouvert : pareil", FO.special(haut) == "NORMAL+" and all(f(*q)[3] < 3 for q in hors) and all(est(f(*q), (0, 0, 255)) for q in croix))
sel(haut); NK.folder(do="NEW", name="Boîte"); k = next(o for o in s.objects if dossier.is_ctl(o)); c = dossier.folder(k, s); sel(haut); NK.keep_alpha(); ok("retirée", FO.special(haut) is None, FO.special(haut))
sel(k); NK.keep_alpha(); ok("sur un dossier", FO.special(c) == "NORMAL+", FO.special(c)); f = rendu("dossier"); ok("le dossier entier ne se voit que sur le dessous", all(f(*q)[3] < 3 for q in hors) and all(est(f(*q), (0, 0, 255)) for q in croix), ([f(*q) for q in croix[:2]], [f(*q) for q in hors[:2]]))
sel(k); NK.keep_alpha(); ok("remis comme avant", FO.special(c) is None and not FO.wanted(s), FO.special(c))
# retrouver le média d'un calque
i = bpy.data.images.new("un", 8, 8); i.filepath_raw, i.file_format = D + "un.png", "PNG"; i.save(); bpy.data.images.remove(i); NK.import_footage(filepath=D + "un.png"); im = C.object; P.stale()
x = next(x for x in P.media() if x.name == "un.png"); d = R.new("Rushes"); R.put(x, d); R.change(d, ouvert=False); C.window_manager.ak_search = "introuvable"; V.chosen.clear(); P.stale(); sel(im)
ok("le média du calque", NK.layer_source() == {"FINISHED"} and V.chosen == [x.key], V.chosen); ok("son dossier s'ouvre, la recherche se vide", next(q for q in P.folders() if q["id"] == d)["ouvert"] and C.window_manager.ak_search == "" and x.key in {q.key for q in V.rows(C.window_manager)})
V.chosen.clear(); sel(bas); ok("une forme ne vient d'aucun fichier", NK.layer_source() == {"CANCELLED"} and not V.chosen)
print("FIN")
