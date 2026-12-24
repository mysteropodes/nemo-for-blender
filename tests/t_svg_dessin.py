"""SVG d'Illustrator, de Figma et d'Inkscape : en calques, en métrage, et en traits dans un dessin d'Animation 2D"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import numpy as np, bpy
from bl_ext.user_default.nemo_kit import anim2d, documents, footage, footage_ops, paint, svg2d, press
import svg_fabrique; D = OUT + "/svg/src"; svg_fabrique.ecrire(D); C = bpy.context
def neuf(w=800, h=500):
    compo(w, h, (1, 1, 1)); sc.frame_start = 1; sc.frame_set(1); sc.ak_2d = False
def vue(n):
    sc.view_layers[0].update(); sc.render.filepath = f"{OUT}/svg/{n}.png"; bpy.ops.render.render(write_still=True); i = bpy.data.images.load(sc.render.filepath); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); w, h = i.size; bpy.data.images.remove(i); return p.reshape(h, w, 4)[::-1, :, :3]
def poser(n, how, **k): return bpy.ops.nemo_kit.import_footage("EXEC_DEFAULT", True, directory=D, files=[{"name": n}], how=how, **k)
P = {}
for n in ("illustrator", "figma", "inkscape"):
    w, h = (756, 472) if n == "inkscape" else (800, 500)
    neuf(w, h); r = poser(n + ".svg", "COMP"); c = bpy.data.collections.get(n); ok(f"{n} : en calques", "FINISHED" in r and c is not None, r); P[n] = a = vue(n + "_calques"); print("NOMS", n, [x.name for x in (c.all_objects if c else ()) if x.get("ak_calque") and "ak_ctl" not in x])
    neuf(w, h); poser(n + ".svg", "FOOTAGE"); b = vue(n + "_metrage"); d = float((np.abs(a - b).max(-1) > .2).mean()); ok(f"{n} : en métrage, la même image", d < .012, d)
    neuf(w, h); r = poser(n + ".svg", "DRAWING"); o = C.object; ok(f"{n} : en traits", o.type == "GREASEPENCIL", o.type); b = vue(n + "_traits"); d = float((np.abs(a - b).max(-1) > .2).mean()); dr = o.data.layers[0].frames[0].drawing; print("TRAITS", n, len(dr.strokes), sum(len(q.points) for q in dr.strokes), f"{d:.4f}")
neuf(); o = paint.new_layer(C, "Mon dessin"); C.view_layer.objects.active = o; o.select_set(True); o.location = (1, .5, 0); o.rotation_euler.z = .4; o.scale = (.7, .7, 1); C.view_layer.update(); dr = o.data.layers[0].frames[0].drawing; dr.add_strokes([3]); dr.tag_positions_changed()
sc.ak_2d = True; sc.frame_set(6); bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); ok("on peut importer le pinceau en main", footage_ops.AK_OT_import_footage.poll(C)); poser("illustrator.svg", "DRAWING"); dr = o.data.layers[0].frames[0].drawing
ok("les traits rejoignent le dessin affiché, sans calque de plus", len(dr.strokes) > 8 and len([q for q in sc.objects if q.type == "GREASEPENCIL"]) == 1 and len(o.data.layers[0].frames) == 1, len(dr.strokes)); ok("et le pinceau reste en main", C.mode == "PAINT_GREASE_PENCIL", C.mode); bpy.ops.object.mode_set(mode="OBJECT")
b = vue("dans_un_calque_tourne"); d = float((np.abs(P["illustrator"] - b).max(-1) > .2).mean()); ok("calque déplacé et tourné : le document tombe quand même droit, à sa place", d < .05, d)
i = max(range(len(dr.strokes)), key=lambda q: len(dr.strokes[q].points)); s = dr.strokes[i]; ok("un trait importé se retouche point par point", len(s.points) > 8)
sc.ak_2d = False; neuf(); t = open(D + "/figma.svg", encoding="utf-8").read(); svg2d._seen["mark"] = ""
ok("coller : reconnu comme SVG", svg2d.waiting(t) and not svg2d.waiting("bonjour <svg>") and not svg2d.waiting("")); said = svg2d.paste(C, t); ok("coller un SVG de Figma : ses calques arrivent", bool(said) and any(k.name.startswith("SVG collé") for k in bpy.data.collections), said)
svg2d._seen["mark"] = svg2d._mark(t); ok("copier ensuite un calque : c'est lui qui se colle", svg2d.paste(C, t) is None)
