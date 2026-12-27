import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
compo(); A = bpy.ops.nemo_kit.add_layer; D = OUT + "/src/"
lin = lambda v: v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
srgb = lambda v: round(255 * (v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055))
a, c = (.2, .5, .8), (.6, .3, .1)
A(kind="SOLID", color=a); A(kind="SOLID", color=c); o = bpy.context.object; m = o.active_material
import random; from bl_ext.user_default.nemo_kit import blending, fusion, fusion_modes as FM, folders, precomp; import ref_fusion as REF
enc = lambda v: v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055
E = lambda q: tuple(enc(v) for v in q)
def vu(q, al, fond=(0, 0, 0)): return tuple(round(255 * enc(lin(x) * al + y * (1 - al))) for x, y in zip(q, fond))
# les anciens projets : Produit, Superposition et Addition gardent leur calcul tant qu'on ne choisit rien
OLD = {"MULTIPLY": lambda x, y: x * y, "SCREEN": lambda x, y: x + y - x * y, "ADD": lambda x, y: min(1, x + y), "NORMAL": lambda x, y: y}
def ancien(m, mode): m.ak_mode = mode; m.pop("ak_fusion", None); blending.apply_mode(m)
for mode, fn in OLD.items():
    ancien(m, mode); f = rendu("vieux_" + mode); att = tuple(srgb(fn(x, y)) for x, y in zip(a, c)); ok("ancien projet, " + mode, proche(f(240, 135), att, 1), (f(240, 135)[:3], att))
ancien(m, "MULTIPLY"); o["ak_opacite"] = 0.0; o.update_tag(); f = rendu("mode_op0"); ok("ancien produit a 0 = invisible", proche(f(240, 135), tuple(srgb(x) for x in a)), f(240, 135))
# chaque mode contre sa formule, plein puis à 40 %
pire = 0
for op in (100.0, 40.0):
    o["ak_opacite"] = op; o.update_tag()
    for mode in FM.ORDER:
        if mode == "DISSOLVE" or mode.startswith(("STENCIL", "SILHOU")): continue
        m.ak_mode = mode; f = rendu("m_" + mode); q, al = REF.pile(mode, E(a), 1.0, E(c), op / 100); att = vu(q, al) if mode != "NORMAL" else tuple(srgb(y * op / 100 + x * (1 - op / 100)) for x, y in zip(a, c))
        e = max(abs(x - y) for x, y in zip(f(240, 135), att)); pire = max(pire, e); ok(f"{mode} à {op:.0f} %", e <= 1, (f(240, 135)[:3], att))
print("INFO écart le plus grand, sur 255 :", pire)
ok("rien ne reste d'un rendu", not [q for q in bpy.data.scenes if q.name.startswith("Nemo Kit – ")] and not [g for g in bpy.data.node_groups if g.name.startswith("Nemo Kit – ")] and sc.compositing_node_group is None, [s.name for s in bpy.data.scenes])
m.ak_mode = "DISSOLVE"; f = rendu("m_DISSOLVE"); L = [f(x, y)[:3] for x in range(100, 300) for y in range(60, 200)]; h, b = tuple(srgb(v) for v in c), tuple(srgb(v) for v in a)
ok("Dissoudre : des pixels entiers, 40 % du calque", all(proche(q, h) or proche(q, b) for q in L) and abs(sum(proche(q, h) for q in L) / len(L) - .4) < .02, sum(proche(q, h) for q in L) / len(L))
o.scale = (.5, .5, 1); o["ak_opacite"] = 100.0; bg = (.1, .1, .2); from bl_ext.user_default.nemo_kit import comp; comp.set_background(sc, bg)
m.ak_mode = "STENCIL_ALPHA"; f = rendu("m_STENCIL"); ok("Alpha métrique : le dessous seulement sous le calque", proche(f(240, 135), tuple(srgb(v) for v in a)) and proche(f(20, 20), tuple(srgb(v) for v in bg)), (f(240, 135), f(20, 20)))
m.ak_mode = "SILHOUETTE_ALPHA"; f = rendu("m_SILHOUETTE"); ok("Silhouette alpha : un trou", proche(f(20, 20), tuple(srgb(v) for v in a)) and proche(f(240, 135), tuple(srgb(v) for v in bg)), (f(240, 135), f(20, 20)))
sc.render.film_transparent = True; f = rendu("m_trou"); ok("export transparent : le trou est transparent", f(240, 135)[3] == 0 and f(20, 20)[3] == 255, (f(240, 135), f(20, 20)))
m.ak_mode = "MULTIPLY"; o.scale = (1, 1, 1); a_ = [x for x in sc.objects if x.get("ak_calque") and x != o][0]; a_["ak_opacite"] = 0.0; a_.update_tag(); f = rendu("m_vide"); ok("sur du vide, le calque reste tel quel", proche(f(240, 135), (*[srgb(v) for v in c], 255)), f(240, 135))
a_["ak_opacite"] = 100.0; a_.update_tag(); sc.render.film_transparent = False
# l'ordre : un calque normal au-dessus n'est pas touché, un calque passé sous l'autre non plus
A(kind="RECT", color=(1, 1, 0)); r = bpy.context.object; r.scale = (.2, .2, 1); f = rendu("ordre_dessus"); prod = vu(*REF.pile("MULTIPLY", E(a), 1., E(c), 1.))
ok("calque du dessus intact", proche(f(240, 135), (255, 255, 0)) and proche(f(20, 20), prod, 1), (f(240, 135), f(20, 20), prod))
r.active_material.ak_mode = "DIFFERENCE"; f = rendu("deux"); q = REF.pile("DIFFERENCE", [v / 255 for v in prod], 1., (1, 1, 0), 1.)[0]; ok("deux modes l'un sur l'autre", proche(f(240, 135), [round(v * 255) for v in q], 2), (f(240, 135), [round(v * 255) for v in q]))
# un dossier se fond d'un bloc
sel = [x for x in sc.objects if x.get("ak_calque") and x != a_]
for x in sc.objects: x.select_set(x in sel)
bpy.context.view_layer.objects.active = r; r.active_material.ak_mode = m.ak_mode = "NORMAL"; bpy.ops.nemo_kit.folder(do="NEW"); d = next(k for k in sc.collection.children_recursive if precomp.ctl(k))
for x in sc.objects: x.select_set(x == precomp.ctl(d))
bpy.context.view_layer.objects.active = precomp.ctl(d); bpy.ops.nemo_kit.set_mode(mode="MULTIPLY"); f = rendu("dossier"); y = vu(*REF.pile("MULTIPLY", E(a), 1., (1, 1, 0), 1.))
ok("dossier fondu d'un bloc", d.ak_mode == "MULTIPLY" and proche(f(240, 135), y, 1) and proche(f(20, 20), prod, 1), (f(240, 135), y, f(20, 20), prod))
r.active_material.ak_mode = "SCREEN"; f = rendu("dossier2"); q = [v for v in REF.pile("SCREEN", E(c), 1., (1, 1, 0), 1.)[0]]; y = vu(*REF.pile("MULTIPLY", E(a), 1., q, 1.)); ok("un mode dans un dossier fondu", proche(f(240, 135), y, 1), (f(240, 135), y))
# mode suivant, précédent
bpy.ops.nemo_kit.mode_step(d=1); ok("mode suivant", d.ak_mode == "COLOR_BURN", d.ak_mode); bpy.ops.nemo_kit.mode_step(d=-1); bpy.ops.nemo_kit.mode_step(d=-1); ok("mode précédent", d.ak_mode == "DARKEN", d.ak_mode)
# enregistrer, rouvrir
g = rendu("avant")(240, 135); bpy.ops.wm.save_as_mainfile(filepath=OUT + "/fusion.blend"); bpy.ops.wm.open_mainfile(filepath=OUT + "/fusion.blend"); import commun; sc = commun.sc = bpy.context.scene
f = rendu("rouvert"); ok("rouvert, pareil", f(240, 135) == g and "ak_fusion" in next(k for k in sc.collection.children_recursive if precomp.ctl(k)), (f(240, 135), g))
# un import donne tous les modes
from bl_ext.user_default.nemo_kit import modes; ok("imports : aucun mode remplacé", not [k for k in modes.NAMES if modes.pick(k)[1]], [modes.pick(k) for k in modes.NAMES if modes.pick(k)[1]]); ok("mêmes noms partout", all(FM.NAMES[k] == v for k, v in modes.NAMES.items()), [(k, v, FM.NAMES[k]) for k, v in modes.NAMES.items() if FM.NAMES[k] != v])
compo(); A(kind="GRADIENT", color=(1, 1, 1)); f = rendu("degrade"); ok("degrade", f(240, 260)[0] > f(240, 135)[0] > f(240, 10)[0] + 20, (f(240, 260)[0], f(240, 135)[0], f(240, 10)[0]))
compo(); bpy.ops.nemo_kit.import_footage(filepath=D + "film.mp4"); film = bpy.context.object
A(kind="RECT", color=(1, 1, 1)); r = bpy.context.object; r.scale = (.3, .3, 1)
film.select_set(True); r.select_set(True); bpy.context.view_layer.objects.active = r; print(bpy.ops.nemo_kit.matte())
f, g = rendu("cache_02", 2), rendu("cache_40", 40)
ok("video dans la forme seulement", f(240, 135)[0] > 200 and g(240, 135)[2] > 200 and proche(f(20, 20), (0, 0, 0, 255)), (f(240, 135), g(240, 135), f(20, 20)))
film.location.x = 2.4; f = rendu("cache_dec", 3); ok("l'image se deplace dans le cache", f(200, 135)[0] < 10 and f(270, 135)[0] > 200, (f(200, 135), f(270, 135)))
film.select_set(True); r.select_set(True); bpy.context.view_layer.objects.active = r; bpy.ops.nemo_kit.matte(); r.active_material.ak_mode = "ADD"; f = rendu("cache_x2", 3); ok("cache refait + mode", f(270, 135)[0] > 200 and f(200, 135)[0] < 10)
# calque 3D : texte derrière un cube
compo(mode="3D"); A(kind="SOLID", color=(1, 0, 0)); s = bpy.context.object; bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0)); cube = bpy.context.object
cube.select_set(False); s.select_set(True); bpy.context.view_layer.objects.active = s
f = rendu("3d_a"); s.location.z = 3; f2 = rendu("3d_b"); ok("devant puis derriere", True, (f(240, 135), f2(240, 135)))
s.location.z = -2; bpy.ops.nemo_kit.layer_3d(); f = rendu("3d_c"); s.location.z = 2; f2 = rendu("3d_d")
ok("3D : cube devant, puis calque devant", not proche(f(240, 135), (255, 0, 0, 255), 20) and proche(f2(240, 135), (255, 0, 0, 255)) and abs(s.delta_location.z - .01) < 1e-6, (f(240, 135), f2(240, 135), s.delta_location.z))      # il garde son rang : un centième, le seul de la pile
sc["ak_compo"] = False; sc.cursor.location = (1, 2, 3); A(kind="TEXT"); t = bpy.context.object; ok("scene 3D : au curseur", tuple(t.location) == (1, 2, 3) and t.get("ak_3d"))
