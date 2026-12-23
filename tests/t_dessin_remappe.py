"""Des dessins image par image dans un dossier au temps remappé : le bon dessin à chaque image, avec ou sans flou, avec le kit et sans lui"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.environ["AK_TESTS"] + "/t_gros_projet.py").read().split("t0 = time.time()")[0])
from bl_ext.user_default.nemo_kit import temps_lecture
D = OUT + "/dessin_remappe"; os.makedirs(D, exist_ok=True); compo(480, 270); sc.frame_end = 60; X = {0: -1.8, 10: -.9, 20: 0, 30: .9, 40: 1.8}
o = paint.new_layer(C, "Dessin")
for l in o.data.layers:
    for f in [q.frame_number for q in l.frames]: l.frames.remove(f)
for f, x in X.items():
    d = o.data.layers[0].frames.new(f).drawing; d.add_strokes([12])
    for i, p in enumerate(d.strokes[0].points): p.position = (x, -.5 + i / 11, 0); p.radius = .12; p.opacity = 1
    d.tag_positions_changed()
k = precomp.ctl(folders.new(C, [o])); k.name = "Lent"; tri(); folder_time.on(k, sc, [(0, 0), (60, 40)])
for fc in T.curves_of(k):
    for q in fc.keyframe_points: q.interpolation = "LINEAR"
tri(); F = (0, 14, 15, 16, 29, 30, 31, 44, 45, 46, 60)
def ou(p):
    i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.array(i.pixels[:]).reshape(270, 480, 4); bpy.data.images.remove(i); a = v[..., 0] * v[..., 3]; L = np.nonzero(a.max(0) > .15)[0]; G = [g for g in np.split(L, np.nonzero(np.diff(L) > 4)[0] + 1) if len(g)]; return [round((g.mean() - 239.5) / 100, 2) for g in G]
veut = {f: X[max(q for q in X if q <= f * 2 / 3 + .01)] for f in F}; im = sc.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"
juste = lambda V: {f: (v, veut[f]) for f, v in V.items() if len(v) != 1 or abs(v[0] - veut[f]) > .06}
for flou in (False, True):
    sc.render.use_motion_blur = flou; C.view_layer.update(); V = {}
    for f in F: sc.frame_set(f); sc.render.filepath = f"{D}/k{int(flou)}_{f}.png"; bpy.ops.render.render(write_still=True); V[f] = ou(sc.render.filepath)
    ok(f"avec le kit, flou {flou}", not juste(V), juste(V) or V)
    bpy.ops.wm.save_as_mainfile(filepath=f"{D}/d{int(flou)}.blend", copy=True)
nu = "import bpy\n" + "".join(f"bpy.ops.wm.open_mainfile(filepath='{D}/d{n}.blend', use_scripts=False); s = bpy.data.scenes[{sc.name!r}]\nfor q in {F!r}: s.frame_set(q); s.render.filepath = '{D}/n{n}_%d.png' % q; bpy.ops.render.render(write_still=True, scene=s.name)\n" for n in (0, 1))
env = {a: q for a, q in os.environ.items() if not a.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = D + "/vide"; os.makedirs(D + "/vide", exist_ok=True); open(D + "/nu.py", "w").write(nu)
x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", D + "/nu.py"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=140 * 2 * float(os.environ.get("LENT", 1))); open(D + "/nu.log", "w").write(x.stdout + x.stderr)
for n in (0, 1): V = {f: ou(f"{D}/n{n}_{f}.png") for f in F}; ok(f"sans le kit, flou {bool(n)}", not juste(V), juste(V) or "")
ok("rien ne reste sur le dessin", [m.name for m in o.modifiers if m.type == "GREASE_PENCIL_TIME"] == [temps_lecture.GP], [m.name for m in o.modifiers])
r = tween.compute(o, 0, 10, {"step": 1, "live": True, "curve": (0, 0, 1, 1), "arc": 0.0, "sig": 0}); sc.render.use_motion_blur = False; tri(); sc.frame_set(9); sc.render.filepath = D + "/inter.png"; bpy.ops.render.render(write_still=True); v = ou(sc.render.filepath); ok("un dessin calculé, au temps du dossier", len(v) == 1 and abs(v[0] - (-1.8 + .9 * .6)) < .08, (r, v))
print("FIN")
