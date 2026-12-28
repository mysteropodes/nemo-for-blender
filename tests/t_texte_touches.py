"""Régler un texte au clavier, et copier une expression sans sa valeur ni ses clés"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
from bl_ext.user_default.nemo_kit import lettres as Y, fx_clip, expr_notes as EN, expr_commandes as EC, units, texte_touches as TT
from bl_ext.user_default.nemo_kit.reperes import ROT, OPA
C, NK, T, PX = bpy.context, bpy.ops.nemo_kit, units.T(), TT.PX
def sel(*L):
    for x in C.scene.objects: x.select_set(x in L)
    C.view_layer.objects.active = L[-1]; C.view_layer.update()
def choisir(a, b):
    bpy.ops.font.move(type="TEXT_BEGIN")
    for _i in range(a): bpy.ops.font.move(type="NEXT_CHARACTER")
    for _i in range(b - a): bpy.ops.font.move_select(type="NEXT_CHARACTER")
M = lambda: [f.material_index for f in o.data.body_format]; pr = lambda a, b: abs(a - b) < 1e-3
compo(1920, 1080); NK.add_layer(kind="TEXT"); o = C.object; d = o.data; d.body = "Bonjour toi"; C.view_layer.update(); z = d.size * PX
NK.text_touch(do="SIZE", by=1); NK.text_touch(do="SIZE", by=10); ok("calque choisi : la taille", pr(d.size * PX, z + 11), (z, d.size * PX))
NK.text_touch(do="TRACK", by=2); NK.text_touch(do="LEAD", by=2); ok("écartement et interligne", pr(d.space_character, 1.02) and d.space_line > 1, (d.space_character, d.space_line))
for k in ("CENTER", "RIGHT", "LEFT"): NK.text_touch(do=k); ok("aligner : " + k, d.align_x == k)
d.keyframe_insert("size", frame=0); C.scene.frame_set(10); v = d.size; NK.text_touch(do="SIZE", by=5); K = [k.co[:] for l in d.animation_data.action.layers for s in l.strips for b in s.channelbags for c in b.fcurves for k in c.keyframe_points]; ok("taille animée : une clé de plus", len(K) == 2 and pr(d.size, v + 5 / PX), K)
d.animation_data_clear(); C.scene.frame_set(0); z = d.size * PX; bpy.ops.object.mode_set(mode="EDIT"); choisir(2, 5); NK.text_touch(do="SIZE", by=10); o.update_from_editmode(); k = Y.styles(o)
ok("pendant l'écriture : les lettres choisies seulement", pr(d.size * PX, z) and M() == [0, 0, 1, 1, 1] + [0] * 6 and pr(k[0][1], 100 + 1000 / z), (M(), k, z)); NK.text_touch(do="SIZE", by=10); o.update_from_editmode(); ok("deux fois : elles grandissent encore", M() == [0, 0, 1, 1, 1] + [0] * 6 and pr(Y.styles(o)[0][1], 100 + 2000 / z), (M(), Y.styles(o)))
bpy.ops.font.select_all(); q = Y.styles(o)[0][1]
for _i in (1, 2): NK.text_touch(do="SIZE", by=5)
o.update_from_editmode(); ok("tout choisi, deux fois : le texte entier, les grandes lettres restent plus grandes", pr(d.size * PX, z + 10) and M() == [0, 0, 1, 1, 1] + [0] * 6 and pr(Y.styles(o)[0][1], q) and d.has_selection, (d.size * PX, z, M(), Y.styles(o)))
choisir(1, 4); NK.text_touch(do="SIZE", by=1); o.update_from_editmode(); q = M(); ok("à cheval sur deux styles : elles restent choisies", d.has_selection and o.mode == "EDIT" and [i for i, m in enumerate(TT.choix.chosen(o)[1]) if m == q[1]] == [1, 2, 3], q)
bpy.ops.object.mode_set(mode="OBJECT"); C.view_layer.update()
# l'expression seule
NK.add_layer(kind="RECT", color=(1, 0, 0)); a = C.object; NK.add_layer(kind="RECT", color=(0, 1, 0)); b = C.object; a.location.x = 2; a.keyframe_insert("location", frame=0); a.location.x = 3; a.keyframe_insert("location", frame=10); b.location = (-1, 1, 0); C.view_layer.update()
if EC.put(a, "location", "[value[0] + 100, value[1]]") is None:
    EC.put(a, ROT, "45"); fx_clip.pick(("PROP", a.name, "location", None)); sel(a); ok("copiée", NK.expr_copy() == {"FINISHED"})
    sel(b); n = NK.press(do="PASTE"); C.view_layer.update(); w = b.matrix_world.translation; r = EN.rec(b, "location"); ok("collée : l'expression, sans les clés ni la valeur", r and "100" in r["t"] and not T.curves_for(b, "location") and pr(w.x, -1 + 100 / PX) and pr(w.y, 1), (n, r, w[:])); ok("et rien d'autre", EN.rec(b, ROT) is None)
    fx_clip.clear(); sel(a); NK.expr_copy(); sel(b); NK.press(do="PASTE"); ok("sans propriété choisie : toutes celles du calque", EN.rec(b, ROT)["t"] == "45")
    fx_clip.clear(); sel(o); ok("un calque sans expression : rien", NK.expr_copy() == {"CANCELLED"}); ok("la copie d'avant tient toujours", len(fx_clip.held["L"]) == 2)
    sel(a); fx_clip.pick(("PROP", a.name, "location", None)); NK.press(do="COPY"); ok("Copier garde tout, comme avant", fx_clip.held["L"][0]["keys"] and fx_clip.held["L"][0]["drive"])
else: ok("le moteur JavaScript marche ici", False)
print("FIN")
