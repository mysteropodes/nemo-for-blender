"""Cadres de caméra : la feuille, les deux cadres, le plan filmé et ses clés, l'image rendue, le décor qui reste au milieu"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import cadrage as ca, guides2d as g, guides_decor as gd
s = bpy.context.scene; compo(480, 270); f, d = s.ak_flot, s.ak_cadrage; C = bpy.context
near = lambda a, b, e=.01: np.allclose(np.asarray(a, float), np.asarray(b, float), atol=e); P = lambda: {n: np.array(q) for n, q, _c in g.handles(f)}
taille = lambda q=s: (q.render.resolution_x, q.render.resolution_y)
for k in ca.FEUILLES:
    W, H = ca.feuille(k, 480, 270); A, B = ca.depart(k, 480, 270); ok(k + " : les cadres proposés tiennent sur la feuille", near(ca.borne(A, 480, 270, W, H), A, 1) and near(ca.borne(B, 480, 270, W, H), B, 1), (W, H, A, B))
f.persp = True; s.ak_perspective.kind = "ROOM"; D0 = gd.lit(s)
f.cadre = True; ok("allumé : deux cadres de la taille de l'image, au milieu", tuple(d.image) == (480, 270) and near(d.a, (0, 0, 480)) and {"ka", "kb", "ka0", "kb3"} <= set(P()))
d.feuille = "pano"; ok("panoramique : la compo s'élargit", taille() == (960, 302) and near(d.a, (-240, 0, 480)) and near(d.b, (240, 0, 480)), taille())
D1 = gd.lit(s); ok("le décor reste au milieu", near(D1.V - D0.V, (240, 16), .01) and near(D1.bas, D0.bas)); q = P()["d0"]; g.move(f, "d0", 5, 5); ok("et se règle toujours", near(P()["d0"], q + (5, 5), .1)); D2 = gd.lit(s); ok("sans dériver", near(gd.lit(s).V, D1.V, .01))
f.persp = False
g.move(f, "ka", 100, 5); ok("un cadre se déplace", near(d.a, (-140, 5, 480))); g.move(f, "ka", -900, 0); ok("sans sortir de la feuille", near(d.a, (-240, 5, 480))); g.move(f, "ka", 0, -5)
q = P(); g.move(f, "kb0", 120, 0); z = P(); ok("un coin tiré, celui d'en face reste", near(z["kb2"], q["kb2"], .01), tuple(d.b))
d.b = (240, 0, 480); g.move(f, "kb0", 120, 67.5); ok("la moitié de l'image", near(P()["kb2"], q["kb2"], .01) and near(d.b[2], 360, 1), tuple(d.b)); d.b = (240, 0, 240)
# deux carrés sur la feuille, au milieu de chaque cadre
def carre(x, c):
    bpy.ops.mesh.primitive_plane_add(size=.4, location=(x, 0, 0)); o = C.object; m = bpy.data.materials.new("m"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); e = t.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (*c, 1); t.links.new(e.outputs[0], t.nodes.new("ShaderNodeOutputMaterial").inputs[0]); o.data.materials.append(m); return o
from bl_ext.user_default.nemo_kit.comp import PX
carre(-240 / PX, (1, 0, 0)); carre(240 / PX, (0, 0, 1))
bpy.ops.nemo_kit.cadrage(do="C_FILM"); q = C.scene; L = ca.plans(s); ok("le plan filmé s'ouvre, à la taille de l'image", q != s and len(L) == 1 and L[0][0] == q and taille(q) == (480, 270) and (q.frame_start, q.frame_end) == (s.frame_start, s.frame_end), (q.name, taille(q)))
o = L[0][1]
def rend(nom, x):
    q.frame_set(x); q.eevee.taa_render_samples = 8; im = q.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; q.render.filepath = os.path.join(OUT, nom + ".png"); bpy.ops.render.render(write_still=True, scene=q.name)
    i = bpy.data.images.load(q.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; p = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], -1)[:, :, :3]; return p
def cadre(p, k):
    y, x = np.nonzero(p[:, :, k] > .5); return (x.mean(), y.mean(), np.ptp(x) + 1) if len(x) else None
pose = lambda z, c: z and near(z[:2], (239.5, 134.5), 1) and abs(z[2] - c) < 4
a, b = rend("debut", q.frame_start), rend("fin", q.frame_end); c = round(.4 * PX)
ok("début : le carré rouge au milieu, à sa taille", pose(cadre(a, 0), c) and cadre(a, 2) is None, cadre(a, 0)); ok("fin : le bleu au milieu, deux fois plus grand", pose(cadre(b, 2), 2 * c) and cadre(b, 0) is None, cadre(b, 2))
C.window.scene = s; cour = lambda: [k for fc in ca.T().curves_of(o) for k in fc.keyframe_points]; ech = lambda: next([k.co.y for k in fc.keyframe_points] for fc in ca.T().curves_of(o) if fc.data_path == "scale" and fc.array_index == 0); n = len(cour()); f.cadre = True; T0 = sorted(k.co.x for k in cour())
g.move(f, "kb", 0, -20); d.a = (-200, 0, 400); g.move(f, "ka", 0, 0); ok("bouger un cadre change les clés, sans en ajouter", len(cour()) == n and sorted(k.co.x for k in cour()) == T0 and near(ech(), (1.2, 2)), (n, len(cour()), ech()))
bpy.ops.nemo_kit.cadrage(do="C_FILM"); ok("le même plan s'ouvre encore", C.scene == q and len(ca.plans(s)) == 1); C.window.scene = s; bpy.ops.nemo_kit.cadrage(do="C_PAREIL"); ok("Fin = Début", near(d.a, d.b))
d.feuille = "image"; ok("Image seule : la compo reprend sa taille", taille() == (480, 270))
from bl_ext.user_default.nemo_kit import comp
comp.drop_scene(q); ok("plan supprimé : la feuille n'en garde rien", ca.plans(s) == [])
print("FIN")
