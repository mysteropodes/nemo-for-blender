"""Une compo d'une version plus ancienne garde son image, et le bouton la corrige : les bords d'un export transparent, l'arbre de ses calques d'effets. Annuler la rend comme avant"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import comp_correction, finder, finesse, units
O, C = bpy.ops.nemo_kit, bpy.context
def exporte(nom):
    p = os.path.join(OUT, f"correction_{os.getpid()}_{nom}"); O.export("EXEC_DEFAULT", filepath=p, kind="PNG", image="PNG8", moteur="BLENDER")
    i = bpy.data.images.load(p + "_0001.png", check_existing=False); i.colorspace_settings.name, i.alpha_mode = "Non-Color", "CHANNEL_PACKED"; w, h = i.size
    a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); return (a.reshape(h, w, 4)[h // 2, w // 2] * 255).round()
def types(): return [n.inputs["Type"].default_value for n in sc.compositing_node_group.nodes if n.bl_idname == "CompositorNodeSetAlpha"]
compo(); sc.frame_start = sc.frame_end = 1
def calque(nom, x): O.add_layer("EXEC_DEFAULT", kind="RECT"); o = C.object; o.name, o.scale, o.location.x = nom, (.3, .3, 1), x; return o
o = calque("voile", 0); units.T().prepare_opacity(o); o["ak_opacite"] = 50.0; o.update_tag(); b = calque("fondu", 1.4); b.active_material.ak_mode = "SCREEN"; C.view_layer.update()
def vue(): return comp_correction.ancienne(sc), O.comp_correct.poll()
sc[finesse.MARQUE] = finesse.JUSTE; ok("une compo d'aujourd'hui n'a rien à corriger", vue() == (False, False), vue()); juste = exporte("neuve")
for v in (None, 1):
    if v is None: del sc[finesse.MARQUE]
    else: sc[finesse.MARQUE] = v
    t = f"marque {v}"; ok(f"une compo d'avant propose la correction, {t}", vue() == (True, True), vue()); x = exporte(t); ok(f"et garde son image, {t}", x[3] == juste[3] and x[0] < juste[0] - 20, (x, juste))
O.comp_correct(); x = exporte("corrigee"); ok("corrigée : la même image qu'une compo neuve", np.abs(x - juste).max() < 2 and not comp_correction.ancienne(sc), (x, juste))
sc[finesse.MARQUE] = 1; bpy.ops.object.select_all(action="DESELECT"); O.add_layer("EXEC_DEFAULT", kind="ADJUST"); O.fx_add(kind="invert"); a = types(); O.comp_correct(); ok("ses calques d'effets aussi", a == ["Apply Mask"] and types() == ["Replace Alpha", "Apply Mask", "Replace Alpha"], (a, types()))
ok("la recherche de commandes le connaît", any(c[2] == "nemo_kit.comp_correct" for c in finder.CMDS), len(finder.CMDS))
print("FIN")
