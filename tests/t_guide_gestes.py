"""Les commandes de docs/PILOTER.fr.md ajoutées en 0.8.7, écrites comme dans le guide : doubler un effet, retourner, glisser dans le temps, régler un texte, copier l'expression seule, garder la transparence"""
import os, sys, runpy; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
from bl_ext.user_default.nemo_kit import units, dossier, fusion_ordre as FO
O, C = bpy.ops.nemo_kit, bpy.context
nemo = runpy.run_path(os.environ["R"] + "/outils/nemo.py", run_name="nemo")
def sel(*L):
    for x in C.scene.objects: x.select_set(x in L)
    C.view_layer.objects.active = L[-1]; C.view_layer.update()
def etat(o): return nemo["calque"](o, C.scene)
compo(); s = bpy.context.scene; s.render.film_transparent = True; T = units.T()
O.add_layer(kind="RECT", color=(1, 0, 0)); a = C.object; a.name = "A"; a.scale = (.4, .4, 1)
O.fx_add(kind="glow"); O.fx_add(kind="blur"); O.fx_pick(i=1); n = len(s.objects);
O.duplicate(); L = etat(a)["effets"]; ok("un effet de plus, pas un calque", len(L) == 3 and L[0]["sorte"] == L[1]["sorte"] and len(s.objects) == n, L)
O.fx_pick(i=0); sel(a); x = a.scale.x; O.layer_flip(axe="X"); ok("retourné", abs(a.scale.x + x) < 1e-5 and a.scale.y > 0, tuple(a.scale)); O.layer_flip(axe="X")
a.keyframe_insert("location", frame=5); O.layers_slide(by=10); fc = next(iter(T.curves_for(a, "location", 0))); ok("glissé avec ses clés", fc.keyframe_points[0].co.x == 15, fc.keyframe_points[0].co.x)
O.layers_slide(to="START"); ok("au début", etat(a)["images"][0] == s.frame_start, etat(a)["images"])
O.add_layer(kind="TEXT"); t = C.object; t.data.body = "Bonjour"; z = t.data.size
O.text_touch(do="SIZE", by=10); ok("texte plus grand", t.data.size > z, (z, t.data.size)); O.text_touch(do="TRACK", by=10); ok("écartement", t.data.space_character > 1, t.data.space_character)
v = t.data.space_line; O.text_touch(do="LEAD", by=10); ok("interligne", t.data.space_line > v, (v, t.data.space_line)); O.text_touch(do="RIGHT"); ok("aligné", t.data.align_x == "RIGHT", t.data.align_x)
O.underline(); u = etat(t)["effets"]; ok("souligné", [q["sorte"] for q in u] == ["souligne"] and u[0]["numero"] == 1, u); O.underline_look(i=1, look="vague"); ok("en vague", t.get("fx1_style") == 3.0, t.get("fx1_style"))
O.underline_trace(i=1); ok("il se dessine", len(etat(t)["cles"].get('["fx1_fin"]', ())) == 2, etat(t)["cles"])
O.expr_text(path="rotation_euler", text="wiggle(2, 10)"); r = O.expr_copy(); ok("expression copiée", r == {"FINISHED"}, r)
sel(a); O.press(do="PASTE"); from bl_ext.user_default.nemo_kit import expr_notes; ok("collée sur l'autre", expr_notes.on(a, "rotation_euler")); ok("ses clés de position restent", len(next(iter(T.curves_for(a, "location", 0))).keyframe_points) == 1)
# au-dessus d'un solide qui remplit la compo : dans un dossier d'un bloc, le calque ne suit que ses voisins
compo(); s = bpy.context.scene; O.add_layer(kind="SOLID", color=(0, 1, 0)); fond = C.object
O.add_layer(kind="RECT", color=(1, 0, 0)); b = C.object; b.scale = (.4, .4, 1); O.add_layer(kind="RECT", color=(0, 0, 1)); h = C.object; h.location.x, h.scale = 1.0, (.4, .4, 1)
sel(h); O.keep_alpha(); ok("nemo.py etat le dit", etat(h)["garde_la_transparence_du_dessous"] and not etat(b)["garde_la_transparence_du_dessous"], etat(h))
f = rendu("fond"); X = range(0, 480, 6); est = lambda p, q: max(abs(u - v) for u, v in zip(p, q)) < 3; bleus = [x for x in X if est(f(x, 135), (0, 0, 255))]
sel(b, h); O.folder(do="NEW", name="Boîte"); k = next(o for o in s.objects if dossier.is_ctl(o)); k.ak_entier = True; C.view_layer.update(); g = rendu("bloc"); apres = [x for x in X if est(g(x, 135), (0, 0, 255))]
ok("sur le solide il se voit en entier, dans le dossier d'un bloc seulement sur son voisin", apres and set(apres) < set(bleus) and all(est(g(x, 135), (0, 255, 0)) for x in set(bleus) - set(apres)), (len(bleus), len(apres)))
print("FIN")
