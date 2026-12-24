"""Un gros projet complet, tout mélangé dans une même compo : mêmes images avec le kit et dans un Blender nu, et ce que coûtent l'enregistrement et l'ouverture"""
import sys, os, time, math, subprocess, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import folders, precomp, fx, layers, exprs, expr_commandes, units, source_text, index, rig, pen, multiparent as mp, folder_time, paint, tween, remap, press
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T(); D = OUT + "/gros"; os.makedirs(D, exist_ok=True); SRC = OUT + "/src/"; F = (0, 7, 13, 25, 38, 50, 61, 74)
def tri(): folders.settle(sc); layers.sync_stack(sc); T.refresh_visibility(sc); C.view_layer.update()
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=1):
    bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind=k, color=color); o = C.object; o.name = name; o.location.x += x; o.location.y += y; o.scale = (s, s, 1); return o
def cles(o, p, *K):
    for f, v in K: setattr(o, p, v); o.keyframe_insert(p, frame=f)
def opa(o, *K):
    T.prepare_opacity(o)
    for f, v in K: o["ak_opacite"] = float(v); o.keyframe_insert(units.OPA, frame=f)
def plage(o, a, b): o.ak_entree, o.ak_sortie, o.ak_duree = a, b, True; return o
def effet(o, k, **v):
    i = fx.add(C, o, k)
    for q in fx.FX[k][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    return i
def forme(name, P, color):
    bpy.ops.object.select_all(action="DESELECT"); o = pen.new_layer(C); o.name = name; pen.write(o.data, [{"closed": True, "pts": [[Vector((x, y, 0))] * 3 + [False] for x, y in P]}]); o.data.fill_mode = "BOTH"; C.view_layer.update(); return o
def fond():
    lay("SOLID", "Fond", (.03, .04, .09)); g = lay("GRADIENT", "Halo", (.1, .3, .8), s=.8); opa(g, (0, 0), (20, 60), (74, 30))
def video():
    A.import_footage(filepath=SRC + "film.mp4"); o = C.object; o.name = "Vidéo"; o.scale = (.35, .35, 1); o.location.x, o.location.y = -2.6, 1.2; remap.on(o, sc, [(0, 0.0), (74, .6)]); effet(o, "hue")
def grille():
    L = []
    for i in range(24):
        o = lay(("RECT", "ELLIPSE")[i % 2], f"Pastille {i + 1}", ((i % 5) / 5, .3, 1 - (i % 4) / 4), x=-3.6 + (i % 12) * .65, y=-1.9 + (i // 12) * .5, s=.07); a = i % 8
        cles(o, "scale", (a, (0, 0, 1)), (a + 12, (.07, .07, 1))); cles(o, "rotation_euler", (a, (0, 0, 0)), (60, (0, 0, 2))); L.append(o)
    c = folders.new(C, L); k = precomp.ctl(c); effet(k, "shadow"); opa(k, (0, 100), (60, 100), (74, 40)); k.name = "Pastilles"
def remappe():
    a = plage(lay("RECT", "Volet", (1, .2, .1), x=2.8, y=1.4, s=.16), 3, 20); b = lay("ELLIPSE", "Bille", (1, .8, .1), x=2.8, y=1.4, s=.1); cles(b, "location", (0, (2.0, 1.4, 0)), (30, (3.6, 1.4, 0))); c = folders.new(C, [a, b]); k = precomp.ctl(c); k.name = "Remappé"; tri(); folder_time.on(k, sc, [(0, 0), (40, 30), (74, 5)])
def imbrique():
    a = lay("RECT", "Dedans", (.1, .8, .5), x=1.2, y=.6, s=.12); b = lay("ELLIPSE", "Dedans 2", (.9, .9, 1), x=1.6, y=.6, s=.08); q = lay("ADJUST", "Réglage"); effet(q, "blur"); k = precomp.ctl(folders.new(C, [a, b, q])); d = lay("RECT", "Dehors", (1, .5, .8), x=1.4, y=.1, s=.06); g = precomp.ctl(folders.new(C, [k, d])); cles(g, "rotation_euler", (0, (0, 0, 0)), (74, (0, 0, .6))); plage(g, 10, 65)
def matte():
    b = lay("SOLID", "Image cachée", (.2, 1, .6)); a = lay("ELLIPSE", "Cache", s=.18); cles(a, "location", (0, (-3, 0, 0)), (50, (0, .2, 0))); plage(a, 5, 60); tri(); T.pick(C, [b]); A.track_matte(do="ABOVE")
def textes():
    t = lay("TEXT", "Titre", (1, .95, .85), y=.5, s=.5); source_text.key(t, 0, "UN"); source_text.key(t, 25, "DEUX"); source_text.key(t, 50, "TROIS"); i = effet(t, "texte"); q = fx.prop(i, "t_debut")
    for f, v in ((0, 0.0), (30, 100.0)): t[q] = v; t.keyframe_insert(f'["{q}"]', frame=f)
    c = lay("TEXT", "Compteur", (.6, .9, 1), x=2.6, y=-.6, s=.3); expr_commandes.put(c, exprs.TEXT, 'Math.round(time * 60) + " %"')
def expressions():
    a = lay("RECT", "Tremble", (1, 0, .4), x=-1, y=-.4, s=.06); expr_commandes.put(a, "location", "wiggle(3, 60)"); b = lay("ELLIPSE", "Suit", (1, 1, 0), s=.05); expr_commandes.put(b, "location", 'thisComp.layer("Tremble").transform.position.valueAtTime(time - .2)'); expr_commandes.put(b, units.OPA, "50 + 50 * Math.sin(time * 4)")
def parents():
    p, q = lay("NULL", "Nul A", x=-1), lay("NULL", "Nul B", x=1); cles(p, "rotation_euler", (0, (0, 0, 0)), (74, (0, 0, 3))); cles(q, "location", (0, (1, 0, 0)), (74, (2, 1, 0))); o = lay("RECT", "Deux parents", (.4, 1, 1), x=.4, y=-1, s=.08); tri(); mp.add(o, p); mp.add(o, q); mp.now(sc)
def membre():
    o = forme("Bras", [(-3.4 + i * .25, -.95) for i in range(9)] + [(-1.4 - i * .25, -.65) for i in range(9)], (1, .6, .3)); paint_(o, (1, .6, .3))
    for x in (-3.3, -2.4, -1.5): rig.add_pin(C, o, x - o.location.x, -.8 - o.location.y, 1, key=False)
def paint_(o, c):
    from bl_ext.user_default.nemo_kit import units as u
    for m in __import__("bl_ext.user_default.nemo_kit.tl_data", fromlist=["x"]).materials(o): m.diffuse_color = (*c, 1)
def traces():
    o = forme("Tracé", [(-.8, 1.1), (.8, 1.1), (.8, 1.8), (-.8, 1.8)], (1, 1, 1)); effet(o, "stroke", fond=0, largeur=8); i = effet(o, "trim"); q = fx.prop(i, "fin")
    for f, v in ((0, 0.0), (45, 100.0)): o[q] = v; o.keyframe_insert(f'["{q}"]', frame=f)
def dessin():
    o = paint.new_layer(C, "Dessin")
    for l in o.data.layers:
        for f in [q.frame_number for q in l.frames]: l.frames.remove(f)
    def pose(f, r):
        d = o.data.layers[0].frames.new(f).drawing; t = np.linspace(0, 1, 24); d.add_strokes([24, 24])
        for s, (a, b) in zip(d.strokes, (((2, -1.6), (3, -.9)), ((3, -.9), (3.6, -1.7)))):
            for p, u in zip(s.points, t): x, y = a[0] * (1 - u) + b[0] * u, a[1] * (1 - u) + b[1] * u + r * math.sin(u * 3); p.position = (x, y, 0); p.radius = .03; p.opacity = 1
        d.tag_positions_changed()
    pose(0, 0); pose(12, .5); pose(40, -.3); print("INTERVALLE", tween.compute(o, 0, 12, {"step": 1, "live": True, "curve": (.6, 0, .3, 1), "arc": 0.0, "sig": 0}))
def modes():
    for n, (m, x) in enumerate((("MULTIPLY", -1), ("SCREEN", 0), ("ADD", 1))): o = lay("ELLIPSE", "Fusion " + m, (1, .4, .1), x=x, y=1.5, s=.12); o.active_material.ak_mode = m; cles(o, "location", (0, (x, 2.4, 0)), (30, (x, 1.5, 0)))
def divers():
    a = lay("RECT", "Rang", (1, 0, 0), x=3.4, y=-.2, s=.08); b = lay("RECT", "Rang 2", (0, 1, 0), x=3.5, y=-.3, s=.08); tri(); index.key(b, 0, 1); index.key(b, 30, 4)
    o = lay("ELLIPSE", "Traînée", (.8, .4, 1), s=.05); cles(o, "location", (0, (-3.5, 1.9, 0)), (60, (3.5, 1.6, 0))); effet(o, "echo")
    v = lay("RECT", "Vite", (1, 1, .3), s=.05); cles(v, "location", (0, (-3.6, -.2, 0)), (74, (3.6, -.2, 0))); v.ak_flou = True; sc.render.use_motion_blur = True
    z = lay("ADJUST", "Vignette"); effet(z, "vignette"); plage(z, 0, 55); lay("RECT", "Éteint", (1, 1, 1)).ak_visible = False
t0 = time.time(); compo(960, 540, (.02, .02, .02)); sc.frame_end = 74; sc.render.use_motion_blur = False
for f in (fond, video, grille, remappe, imbrique, matte, expressions, parents, membre, traces, dessin, modes, textes, divers):
    try: f(); ok("monté : " + f.__name__, True)
    except Exception: traceback.print_exc(); ok("monté : " + f.__name__, False)
tri(); exprs.settle(); mp.now(sc)
for o in [q for q in sc.objects if q.name == "Bras"]:
    L = rig.pins(o); print("PINS", len(L), [type(p).__name__ for p in L][:1])
print("CALQUES", len([o for o in sc.objects if o.get("ak_vis") is not None or o.type != "EMPTY"]), "montage", round(time.time() - t0, 1), "s")
im = sc.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"; sc.render.resolution_percentage = 100
t = time.time()
for q in F: sc.frame_set(q); sc.render.filepath = f"{D}/kit_{q}.png"; bpy.ops.render.render(write_still=True)
rk = (time.time() - t) / len(F); t = time.time()
for q in range(75): sc.frame_set(q)
lecture = (time.time() - t) / 75; p = D + "/gros.blend"; t = time.time(); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); sauve = time.time() - t
nu = f"""import bpy, time
t = time.time(); bpy.ops.wm.open_mainfile(filepath={p!r}, use_scripts=False); s = next(s for s in bpy.data.scenes if s.name == {sc.name!r}); bpy.context.window.scene = s; print('OUVERT', round(time.time() - t, 2)); t = time.time()
for q in range(75): s.frame_set(q)
print('LECTURE', round((time.time() - t) / 75 * 1000, 1)); t = time.time()
for q in {F!r}: s.frame_set(q); s.render.filepath = {D!r} + '/nu_' + str(q) + '.png'; bpy.ops.render.render(write_still=True, scene=s.name)
print('RENDU', round((time.time() - t) / {len(F)}, 2))
"""
env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = D + "/vide"; os.makedirs(D + "/vide", exist_ok=True); open(D + "/nu.py", "w").write(nu)
x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", D + "/nu.py"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=140 * 2 * float(os.environ.get("LENT", 1))); open(D + "/nu.log", "w").write(x.stdout + x.stderr)
def lu(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.array(i.pixels[:]).reshape(540, 960, 4)[::-1]; bpy.data.images.remove(i); return v[..., :3] * v[..., 3:]
for q in F:
    a, b = lu(f"{D}/kit_{q}.png"), lu(f"{D}/nu_{q}.png"); d = np.abs(a - b).max(2) * 255; m = d > 8; y, z = np.nonzero(m); ok(f"image {q}", d.mean() < .3 and m.mean() < .002, (round(float(d.mean()), 3), f"{m.mean() * 100:.2f} % de pixels", (int(z.min()), int(y.min()), int(z.max()), int(y.max())) if len(z) else ""))
print("TEMPS avec le kit : lecture", round(lecture * 1000, 1), "ms/image, rendu", round(rk, 2), "s/image, enregistrer", round(sauve, 2), "s,", os.path.getsize(p) // 1024, "ko ; nu :", " ".join(l for l in x.stdout.splitlines() if l.startswith(("OUVERT", "LECTURE", "RENDU"))))
print("FIN")
