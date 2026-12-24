"""Ancrage animé sur chaque sorte de calque et d'effet : même image que la position calculée à la main ; scripts d'After ; tracé suivi ; fichier rouvert"""
import sys, os, bpy; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anchor, ancre, exprs, folders, fx, fx_pile, mattes, mouse, courbes, paint, scripts, trace, units
ops, T, P = bpy.ops.nemo_kit, units.T(), anchor.PATH
def vide():
    global S
    compo(480, 270); S = bpy.context.scene; S.render.use_motion_blur = False; S.tool_settings.use_keyframe_insert_auto = False
def faire(k, x, y, e=.25):
    ops.add_layer("EXEC_DEFAULT", kind=k); o = bpy.context.object; o.scale = (e, e, 1); o.ak_x, o.ak_y = x, y; return o
def anime(o, dx=40, dy=25):
    S.frame_set(1); mouse.stopwatch(bpy.context, o, P); a = o.ak_ax, o.ak_ay
    for f, r in ((1, 0), (20, 60)): o.ak_r = r; o.keyframe_insert(units.ROT, frame=f)
    S.frame_set(20); o.ak_ax, o.ak_ay = a[0] + dx / o.scale.x, a[1] + dy / o.scale.y; T.key_if_animated(bpy.context, o, P, None)
def image(n, f):
    rendu(n, f); i = bpy.data.images.load(S.render.filepath, check_existing=False); v = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(v); bpy.data.images.remove(i); return v
def main_(L):
    """Retire le mécanisme et pose à la main, image par image, la même place"""
    M = {}
    for f in range(0, 25): S.frame_set(f); M[f] = [(o.matrix_basis.inverted() @ (o.parent.matrix_world @ o.matrix_parent_inverse if o.parent else o.matrix_world.__class__()).inverted() @ o.matrix_world, o.matrix_basis.copy()) for o in L]
    for o in L: anchor.forget(o); courbes._drop(o, P)
    for f, V in M.items():
        for o, (d, b) in zip(L, V):
            o.location[:2] = (b @ d).translation[:2]; o.keyframe_insert("location", frame=f)
def compare(nom, L):
    for o in L: anime(o)
    a = image("m_" + nom.split()[0], 11); S.frame_set(1); z = image("d_" + nom.split()[0], 1); main_(L); b = image("n_" + nom.split()[0], 11); d = np.abs(a - b)
    ok(nom, (d.max() * 255 < 6 or d.mean() * 255 < .002) and np.abs(a - z).max() > .2, (round(float(d.max() * 255), 1), round(float(d.mean() * 255), 3)))
def video_ou_image():
    p = os.path.join(OUT, "mire_ancrage.png"); i = bpy.data.images.new("m", 200, 120); px = np.ones((120, 200, 4), np.float32); px[:60, :100, :3] = (1, 0, 0); px[60:, 100:, :3] = (0, 0, 1); i.pixels.foreach_set(px.ravel()); i.filepath_raw = p; i.file_format = "PNG"; i.save()
    from bl_ext.user_default.nemo_kit.footage import add_image
    o = add_image(bpy.context, p); o.ak_x, o.ak_y = 240, 135; return o
for k in ("shadow", "stroke", "echo", "repeat", "twirl", "wave", "radial", "wipe", "blur", "turb", "tile", "ramp", "extrude"):
    vide(); o = faire("RECT", 240, 135)
    try: fx.add(bpy.context, o, k)
    except Exception as e: ok("effet " + k, False, e); continue
    compare(f"{k} (effet) sur une forme", [o])
vide(); o = faire("TEXT", 240, 135, .5); fx.add(bpy.context, o, "texte"); compare("texte anime lettre par lettre", [o])
vide(); compare("image", [video_ou_image()])
vide(); d = faire("SOLID", 240, 135, .2); m = faire("ELLIPSE", 240, 135, .2); e = mattes.give(bpy.context, d, m); compare("cache et calque cache", [d, m])
vide(); a, b = faire("RECT", 240, 135, .3), faire("ELLIPSE", 300, 135, .1); T.attach(b, a); compare("parent et enfant", [a, b])
vide(); a, b = faire("RECT", 180, 135, .2), faire("ELLIPSE", 300, 135, .2); c = folders.new(bpy.context, [a, b]); from bl_ext.user_default.nemo_kit import precomp; k = precomp.ctl(c); fx.add(bpy.context, k, "shadow") if fx_pile.fits(k, "shadow") else None; compare("dossier", [k])
vide(); a = paint.new_layer(bpy.context); q = a.data.layers[0].frames[0].drawing; q.add_strokes([4])
for p_, v in zip(q.strokes[0].points, ((-1, -.5), (1, -.5), (1, .5), (-1, .5))): p_.position, p_.radius = (*v, 0), .05
q.strokes[0].cyclic = True; compare("dessin", [a])
# tracé suivi : c'est l'ancrage qui suit
vide(); r = faire("ELLIPSE", 240, 135, .8); f_ = faire("RECT", 100, 100, .1); from bl_ext.user_default.nemo_kit import follow, follow_ops
follow_ops.attach(bpy.context, f_, r); S.frame_set(5); bpy.context.view_layer.update(); w = ancre.world(f_); anime(f_, 10, 5); follow.build(f_)
for f in (5, 14): S.frame_set(f); v = ancre.world(f_); m = exprs.matrix(f_, f); ok(f"trace suivi, image {f} : l'ancrage reste sur le trace", f_.constraints.get("AK Suivre") and (v.xy - w.xy).length * 100 < .5, ((v.xy - w.xy).length * 100, m, f_.matrix_world))
# scripts d'After : clés et expression sur Anchor Point
vide(); o = faire("RECT", 200, 100); o.name = "Script"; x0 = o.matrix_world.copy()
r = scripts.launch(OUT + "/a.jsx", code="""var c=app.project.activeItem, l=c.layer(1), p=l.property("ADBE Transform Group").property("ADBE Anchor Point"); var v=p.value; p.setValueAtTime(0,v); p.setValueAtTime(1,[v[0]+50,v[1]+20]); if(p.numKeys!=2) throw new Error("cles "+p.numKeys); var w=p.valueAtTime(1,false); if(Math.abs(w[0]-v[0]-50)>.1) throw new Error("valeur "+w); p.setTemporalEaseAtKey(1,[new KeyframeEase(0,70)],[new KeyframeEase(0,70)]);""")
S.frame_set(int(round(S.render.fps)) + S.frame_start if False else 25); ok("ExtendScript : deux cles d'ancrage", anchor.on(o) and len(T.curves_for(o, P)[0].keyframe_points) == 2 and not getattr(r, "error", None), (getattr(r, "error", None), o.ak_ax))
o = faire("RECT", 200, 100); r = scripts.launch(OUT + "/b.jsx", code="var l=app.project.activeItem.layer(1), v=l.anchorPoint.value; l.anchorPoint.setValue([v[0]+30,v[1]]);"); ok("ExtendScript : poser une valeur reste simple", not anchor.on(o), getattr(r, "error", None))
# rouvrir
vide(); o = faire("RECT", 200, 100); o.name = "R"; anime(o); S.frame_set(9); w = o.matrix_world.copy(); n = OUT + "/ancrage.blend"; bpy.ops.wm.save_as_mainfile(filepath=n); bpy.ops.wm.open_mainfile(filepath=n); S = bpy.context.scene; S.frame_set(3); S.frame_set(9); o = bpy.data.objects["R"]
ok("fichier rouvert : identique", max(abs(x - y) for r1, r2 in zip(w, o.matrix_world) for x, y in zip(r1, r2)) < 1e-5 and anchor.on(o))
print("FIN")
