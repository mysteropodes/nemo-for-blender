"""Un tracé et un texte animés, dans une compo posée dont le temps est remappé, gardent leur heure pendant le rendu final :
un mode de fusion fait rendre la compo par tranches, une compo filmée par une autre scène"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, filmed, folder_time, fusion, pen_points as pp, source_text, trace, units
T = units.T(); A = bpy.ops.nemo_kit; C = bpy.context; D = bpy.data
compo(); H = sc; H.name = "Haut"; H.frame_end = 60; B = H.copy(); B.name = "Bas"; B.use_fake_user = True
C.window.scene = B; A.add_layer(kind="RECT"); o = C.object; o.scale = (.2, .2, 1); P = pp.read(o.data)
for d, f in ((-4, 0), (8, 60)):
    for q in P[0]["pts"]:
        for v in q[:3]: v.x += d
    pp.write(o.data, P); trace.key(o, f)
for q in trace.curve(o).keyframe_points: q.interpolation = "LINEAR"
A.add_layer(kind="TEXT"); t = C.object; t.location.y = -.8; [source_text.key(t, f, v) for f, v in ((0, "UN"), (30, "DEUX"))]
C.window.scene = H; k = cl.place(C, B); C.view_layer.update(); cl.settle(H)
F = next(q for q in H.objects if q.type == "CURVE" and "ak_trace" in q); X = next(q for q in H.objects if q.type == "FONT" and source_text.KEY in q)
im = H.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"
def pose(): return round(sum(p.co.x for p in F.data.splines[0].bezier_points) / 4, 3), X.data.body
VU = []
def note(s, *_a): VU.append((s.name, pose()))
bpy.app.handlers.frame_change_pre.append(note); bpy.app.handlers.render_post.append(lambda s, *_a: VU.append(("fini", pose())))
def rend(f):
    """Rend l'image f → (la pose de la vue, celles vues pendant le rendu, les pixels)"""
    H.frame_set(f); C.view_layer.update(); juste = pose(); fusion.arm(H); VU.clear(); H.render.filepath = os.path.join(OUT, "r.png"); bpy.ops.render.render(write_still=True)
    i = D.images.load(H.render.filepath, check_existing=False); a = np.array(i.pixels[:]); D.images.remove(i); fusion.clean(); return juste, list(VU), a
def ici(nom, f=43):
    juste, vu, a = rend(f); passages = {n for n, _p in vu if n.startswith(fusion.TEMP)}
    ok(nom + " : chaque passage lit la pose de la vue", vu and all(p == juste for _n, p in vu), (juste, vu)); return juste, passages, a

F.active_material.ak_mode = "SCREEN"; C.view_layer.update(); ok("un mode de fusion demande des tranches", fusion.wanted(H))
droit, passages, _a = ici("sans remappage"); ok("et le rendu les a bien prises", len(passages) > 1, passages); ok("sans remappage, l'heure est celle de la compo", droit[1] == "DEUX", droit)
folder_time.on(k, H, [(0, 0), (60, 30)])
for fc in T.curves_of(k):
    for q in fc.keyframe_points: q.interpolation = "LINEAR"
C.view_layer.update(); ok("changer le temps ne pose aucune clé de texte", source_text.keys(X) == [(0, "UN"), (30, "DEUX")], source_text.keys(X))
lent, _p, fondu = ici("remappée"); ok("elle a sa propre heure", lent[1] == "UN" and lent[0] < droit[0] - 1, (droit, lent))
F.active_material.ak_mode = "NORMAL"; C.view_layer.update(); _l, _p, simple = ici("remappée, sans mode"); ok("sur un fond vide, le mode ne change pas l'image", np.abs(fondu - simple).max() < .05, np.abs(fondu - simple).max())
H.render.use_motion_blur = True; F.ak_flou = True; F.active_material.ak_mode = "SCREEN"; C.view_layer.update(); H.frame_set(43); juste = pose(); VU.clear(); fusion.arm(H); bpy.ops.render.render(); fusion.clean()
ok("avec le flou de bougé, le tracé reste autour de sa pose", VU and all(abs(p[0] - juste[0]) < .3 for _n, p in VU), (juste, VU)); H.render.use_motion_blur = False; F.active_material.ak_mode = "NORMAL"

# ---- la compo posée est filmée par sa propre caméra : une autre scène la rend
if not B.camera: comp.comp_camera(B)
k.ak_par_camera = True; C.view_layer.update(); cl.settle(H); C.view_layer.update(); ok("la compo est filmée", filmed.on(k))
_j, passages, _a = ici("filmée"); ok("par sa scène de prise", any("prise" in n for n in passages), passages)
