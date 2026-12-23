"""Les effets de couleur teintent aussi les contours : ceux placés après le contour, ceux du dossier ; les volets les coupent toujours"""
import bpy, os, traceback
import numpy as np
OUT = os.environ["AK_OUT"]
def ok(n, c, d=""): print("RESULTAT", "ok   " if c else "ECHEC", n, d if not c else "")
from bl_ext.user_default.nemo_kit import fx, folders, precomp
C = bpy.context
def neuf():
    bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=2, comp_name="E", color=(0, 0, 0)); sc = C.scene
    sc.render.resolution_percentage = 10; sc.eevee.taa_render_samples = 8
    bpy.ops.nemo_kit.add_layer(kind="RECT", color=(0, 0, 1)); return sc, C.object
def regle(o, i, kind, **v):
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
def pose(o, kind, **v): i = fx.add(C, o, kind); regle(o, i, kind, **v); return i
def vue(sc):
    precomp.settle(sc); C.view_layer.update(); sc.render.filepath = OUT + "/ce.png"; bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(sc.render.filepath); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); w, h = i.size; bpy.data.images.remove(i); return p.reshape(h, w, 4)[..., :3]
def part(p, c): return int((np.abs(p - np.array(c)).max(-1) < .25).sum())
R, V, B = (1, 0, 0), (0, 1, 0), (0, 0, 1)
try:
    sc, o = neuf(); s = pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=60); p = vue(sc); ok("contour rouge sur fond bleu", part(p, R) > 100 and part(p, B) > 100, (part(p, R), part(p, B)))
    f = pose(o, "fill", couleur=(0, 1, 0, 1), opacite=100); p = vue(sc); ok("remplissage après le contour : tout est vert", part(p, R) < 20 and part(p, B) < 20 and part(p, V) > 200, [part(p, c) for c in (R, V, B)])
    st = fx.stack(o); fx.save(o, st[::-1]); p = vue(sc); ok("remplissage avant le contour : le contour garde sa couleur", part(p, R) > 100 and part(p, V) > 100, [part(p, c) for c in (R, V, B)])
    sc, o = neuf(); pose(o, "wipe", fin=50, angle=90, doux=0); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=60); p = vue(sc); w = p.shape[1] // 2; g, d = part(p[:, :w - 6], R), part(p[:, w + 6:], R)
    ok("un volet coupe le contour comme le fond", min(g, d) < 10 < 40 < max(g, d), (g, d))
    sc, o = neuf(); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=60); k = precomp.make(sc, folders.new(C, [o], "D")); precomp.settle(sc); i = pose(k, "fill", couleur=(0, 1, 0, 1), opacite=100); p = vue(sc)
    ok("remplissage du dossier : contour compris", part(p, R) < 20 and part(p, V) > 200, [part(p, c) for c in (R, V, B)])
    fx.drop(k, i); p = vue(sc); ok("effet retiré : le contour revient", part(p, R) > 100, [part(p, c) for c in (R, V, B)])
except Exception: traceback.print_exc(); ok("sans erreur", False)
