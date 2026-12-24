"""La plume de contour progressif : une largeur par endroit, sur une forme et sur le masque d'une image, animée avec le tracé"""
import os, sys, math; sys.path.insert(0, os.environ["R"] + "/tests")
import bpy, numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_pile, pen_points, plume_masque as P, trace
out, C, fails = os.environ["OUT"] if "OUT" in os.environ else "/tmp", bpy.context, []
def ok(n, c, d=""): print("RESULTAT", "ok" if c else "ECHEC", n, d if not c else ""); fails.append(n) if not c else None
bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=4, comp_name="P", color=(0, 0, 0)); S = C.scene
S.render.resolution_percentage = 50; S.eevee.taa_render_samples = 8; S.view_settings.view_transform = "Standard"
def shot(name):
    S.render.filepath = os.path.join(out, name); S.render.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(S.render.filepath + ("" if S.render.filepath.endswith(".png") else ".png")); a = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], 4)[..., 0]; bpy.data.images.remove(i); return a
def edge(a, side):
    """Largeur du fondu, en pixels, sur la ligne (ou la colonne) du milieu"""
    r = a[270]; mid = 480; L = r[:mid] if side == "L" else r[mid:]
    return int(((L > .04) & (L < .9)).sum())
bpy.ops.nemo_kit.add_layer(kind="RECT", color=(1, 1, 1)); o = C.object; C.view_layer.update(); w = o.dimensions.x * 100; o.scale = (480 / w, 400 / (o.dimensions.y * 100), 1)
if o.type != "CURVE": print("type", o.type)
fx.add(C, o, "mask"); fx.rebuild(o); a = shot("sans"); ok("sans plume : bords nets", edge(a, "L") <= 2 and edge(a, "R") <= 2, (edge(a, "L"), edge(a, "R")))
ok("sans plume : le groupe d'avant", not any("plume" in m.node_group.name for m in o.modifiers if m.type == "NODES" and m.node_group))
sp = o.data.splines[0]; k = o.scale.x; right = [p.co.x > sum(q.co.x for q in sp.bezier_points) / len(sp.bezier_points) for p in sp.bezier_points]
P.set_widths(sp, [120 / k if r else 0 for r in right]); fx.rebuild(o); a = shot("droite"); l, r = edge(a, "L"), edge(a, "R")
ok("fondu large à droite, net à gauche", l <= 6 and 35 <= r <= 75, (l, r)); col = [int((a[270 + 40:, x] > .5).sum()) for x in range(480 - 90, 480 + 90, 4)]; ok("la largeur grandit sans marches", max(abs(p - q) for p, q in zip(col, col[1:])) <= 3, col); full = a[270, 480 + 100]; ok("vers l'extérieur : la forme reste pleine", full > .9, full)
P.set_widths(sp, [-120 / k if r else 0 for r in right]); fx.rebuild(o); a = shot("dedans"); ok("vers l'intérieur : rien ne dépasse", a[270, 480 + 126:].max() < .05 and edge(a, "R") > 35, (a[270, 606:].max(), edge(a, "R")))
q = pen_points.read(o.data); ok("les largeurs se lisent avec le tracé", [round(v / P.WAY * k) for v in q[0]["plume"]] == [-120 if r else 0 for r in right], q[0]["plume"])
n = len(q[0]["pts"]); a_ = next(i for i in range(n) if right[i] and right[(i + 1) % n]); pen_points.insert(q[0], a_, .5); pen_points.write(o.data, q); ok("un point ajouté prend la largeur du milieu", abs(o.data.splines[0].bezier_points[a_ + 1].tilt / P.WAY * k + 120) < 1, [p.tilt for p in o.data.splines[0].bezier_points])
S.frame_set(1); trace.key(o, 1); W = P.widths(o.data.splines[0]); S.frame_set(41); P.set_widths(o.data.splines[0], [0] * len(W)); trace.key(o, 41); S.frame_set(21); m = P.widths(o.data.splines[0])
ok("animées avec le tracé", all(abs(x) < 1e-3 or -abs(x) < y < 0 for x, y in zip(W, m)) and any(m), m); ok("une pose suffit à garder la plume", (S.frame_set(41), P.used(o))[1])
# le masque d'une image
import tempfile
from bl_ext.user_default.nemo_kit.footage import add_image
f = os.path.join(tempfile.mkdtemp(), "blanc.png"); i = bpy.data.images.new("blanc", 1920, 1080); i.pixels.foreach_set(np.ones(1920 * 1080 * 4, np.float32)); i.filepath_raw = f; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
bpy.data.objects.remove(o); add_image(C, f); im = C.object
bpy.ops.nemo_kit.add_layer(kind="RECT", color=(1, 1, 1)); m = C.object; C.view_layer.update(); m.scale = (480 / (m.dimensions.x * 100), 400 / (m.dimensions.y * 100), 1); C.view_layer.update()
from bl_ext.user_default.nemo_kit import pen
class R:
    def report(self, *a): pass
pen.cut(R(), C, im, m); a = shot("image_sans"); ok("masque d'image sans plume : net", edge(a, "L") <= 3 and edge(a, "R") <= 3, (edge(a, "L"), edge(a, "R")))
sp = m.data.splines[0]; k = m.scale.x; right = [p.co.x > sum(q.co.x for q in sp.bezier_points) / len(sp.bezier_points) for p in sp.bezier_points]
P.set_widths(sp, [120 / k if r else 0 for r in right]); fx.rebuild(m); fx.rebuild(im); a = shot("image_plume"); l, r = edge(a, "L"), edge(a, "R")
ok("masque d'image : net à gauche, fondu à droite", l <= 6 and 35 <= r <= 80 and a[270, 480] > .95 and a[270, 200] < .02, (l, r, a[270, 480], a[270, 200]))
