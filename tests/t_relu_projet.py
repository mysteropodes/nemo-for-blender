"""Défauts trouvés en relisant la 0.8.5, partie 1 : coller une table de couleurs, dossier ouvert d'un autre projet, compos posées, retouches, cadence"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, cadence, comp, comp_layer as cl, comps, dossier_ouvert, encres, folders, fx, fx_clip, fx_lut, fx_pile, layers, tools, units
T = units.T(); A = bpy.ops.nemo_kit; D = bpy.data; R = os.environ["AK_OUT"] + "/relu_a"; os.makedirs(R, exist_ok=True)
C = bpy.context
def scene(): return bpy.context.scene
def projet(w, h): bpy.ops.wm.read_homefile(app_template="", use_empty=False); commun.sc = scene(); compo(w, h); return scene()
def calque(kind, nom, **k): A.add_layer(kind=kind, **k); o = bpy.context.object; o.name = nom; return o
def tri(s): folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); bpy.context.view_layer.update()
def veille(s):
    n = 0
    while cl.follow() and n < 20: n += 1
    cl.settle(s); cl.log(); bpy.context.view_layer.update()
def compo_neuve(nom, w=320, h=180):
    s = D.scenes.new(nom); comp.setup(s, w, h, 25, 2, (0, 0, 0), "2D", 1); C.window.scene = s; return s

# ---- 1. l'effet copié ne garde rien qui puisse disparaître
compo(320, 180)
f = R + "/x.cube"; open(f, "w").write("LUT_3D_SIZE 2\n" + "\n".join(f"{1 - r} {1 - g} {1 - b}" for b in (0, 1) for g in (0, 1) for r in (0, 1)))
a, b = calque("SOLID", "A"), calque("SOLID", "B"); bpy.ops.ed.undo_push(message="avant")
i = fx.add(C, a, "lut"); fx.set_param(a, i, next(q for q in fx.FX["lut"][3] if q[0] == "fichier"), f); bpy.ops.ed.undo_push(message="table")
T.pick(C, [a]); fx_clip.pick_fx(a, i); A.press(do="COPY")
ok("rien de Blender dans ce qui est copié", not any(isinstance(v, bpy.types.ID) for d in fx_clip.held["L"] for _t, v in d["raw"].values()))
bpy.ops.ed.undo(); b = D.objects["B"]; T.pick(bpy.context, [b]); r = A.press(do="PASTE")
ok("table collée après une annulation", r == {"FINISHED"} and [q[1] for q in fx_pile.stack(b)] == ["lut"] and fx_lut.table(b, 1) is not None, fx_pile.stack(b))
sc = projet(320, 180); C = bpy.context; b = calque("SOLID", "B"); T.pick(bpy.context, [b]); A.press(do="PASTE")
ok("et dans un autre projet, relue dans son fichier", fx_lut.table(b, 1) is not None and tuple(fx_lut.table(b, 1).size) == (4, 2), fx_pile.stack(b))
os.remove(f); sc = projet(320, 180); C = bpy.context; b = calque("SOLID", "B"); T.pick(bpy.context, [b]); n, manque = fx_clip.paste(bpy.context)
ok("fichier disparu : l'effet se pose, et le dit", n == 1 and len(manque) == 1 and fx_lut.table(b, 1) is None, manque)

# ---- 2. un dossier ouvert seul, enregistré dans un autre projet
s = scene(); C = bpy.context
for n in "CDE": calque("SOLID", n)
T.pick(C, [D.objects["C"]]); A.folder(do="NEW"); c = next(c for c in s.collection.children_recursive if c.get("ak_dossier")); A.folder(do="ENTER", name=c.name)
p1, p2 = R + "/un.blend", R + "/deux.blend"; bpy.ops.wm.save_as_mainfile(filepath=p1)
nom = s.name; s.ak_dans = ""; [D.objects.remove(o) for o in list(D.objects) if o.type != "CAMERA"]; calque("SOLID", "Seul"); bpy.ops.wm.save_as_mainfile(filepath=p2); dossier_ouvert.adopt(scene())
bpy.ops.wm.open_mainfile(filepath=p1); s = scene(); avant = {o.name for o in s.collection.objects}; dossier_ouvert.adopt(s)
ok("ouvrir un projet ne range pas ses calques dans le dossier ouvert", s.name == nom and s.ak_dans and {o.name for o in s.collection.objects} == avant and "D" in avant, sorted(avant))
calque("SOLID", "Neuf"); dossier_ouvert.adopt(s); ok("un calque créé ensuite y va bien", "Neuf" not in s.collection.objects and "Neuf" in s.objects)

# ---- 3. raccourcir une compo qui en contient une autre
sc = projet(320, 180); C = bpy.context; hote = scene(); hote.name = "Hote"
logo = compo_neuve("Logo"); o = calque("RECT", "Carre")
for f, x in ((1, -1), (40, 1)): o.location.x = x; o.keyframe_insert("location", index=0, frame=f)
C.window.scene = hote; k = cl.place(C, logo); tri(hote); veille(hote)
cles = lambda: [round(q.co.x, 1) for fc in T.curves_of(o) if fc.data_path == "location" for q in fc.keyframe_points]
def vu(f): hote.frame_set(f); C.view_layer.update(); m = next(x for x in hote.objects if "ak_cp_de" in x and x.type != "EMPTY"); return round(m.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.x, 2)
avant = [vu(f) for f in (15, 20, 30)]
hote.use_preview_range = True; hote.frame_preview_start, hote.frame_preview_end = 11, 40; d = hote.frame_start - 11; A.work(do="TRIM"); tri(hote); veille(hote)
ok("raccourcir l'hôte ne touche pas à la compo posée", cles() == [1.0, 40.0], cles())
ok("et l'image reste la même, décalée", [vu(f + d) for f in (15, 20, 30)] == avant, (avant, [vu(f + d) for f in (15, 20, 30)]))

# ---- 4. rogner ou agrandir une compo qui en contient une posée « par sa caméra »
s = compo_neuve("Decor", 480, 270); me = D.meshes.new("Cube"); me.from_pydata([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)], [], [(0, 1, 3, 2), (4, 6, 7, 5)]); cube = D.objects.new("Cube", me); s.collection.objects.link(cube)
lampe = D.objects.new("Lampe", D.lights.new("Lampe", "SUN")); s.collection.objects.link(lampe)
h2 = compo_neuve("Grande", 480, 270); k = cl.place(C, s); k.ak_par_camera = True; tri(h2); veille(h2); p = calque("SOLID", "Petit"); p.scale = (.3, .3, 1); p.location.x = 1; tri(h2)
ici = lambda: [[round(v, 3) for v in q.location] + [round(v, 3) for v in q.scale] for q in (cube, lampe)]
avant = ici(); E = comps.extent(C, h2); W, H = comp.size_units(h2)
ok("le cadre compte la feuille de la compo filmée", "ak_filme" in k and abs(E[2] - E[0] - W) < .01 and abs(E[3] - E[1] - H) < .01, E)
q = C.window_manager.ak_comps; q.margin = 0; A.comps(do="CROP"); tri(h2); veille(h2); ok("rogner laisse la compo d'origine en place", ici() == avant, ici())
q.use_size, q.size, q.w, q.h, q.fit = True, "CUSTOM", 960, 540, "FIT"; A.comps(do="SET"); tri(h2); veille(h2)
ok("agrandir aussi", ici() == avant and abs(k.scale.x - 2) < .01, (ici(), tuple(k.scale)))

# ---- 5. les retouches partent avec le projet, sans changer d'outil
from bl_ext.user_default.nemo_kit import footage
im = D.images.new("r", 32, 32); im.generated_color = (1, 0, 0, 1); im.filepath_raw = R + "/r.png"; im.file_format = "PNG"; im.save(); D.images.remove(im)
o = footage.add_image(C, R + "/r.png", False); T.pick(C, [o]); C.view_layer.objects.active = o; im = tools.own_image(o); im.pixels.foreach_set(np.zeros(32 * 32 * 4, np.float32)); im.update(); n = im.name
bpy.ops.wm.save_as_mainfile(filepath=R + "/peint.blend"); bpy.ops.wm.open_mainfile(filepath=R + "/peint.blend"); ok("les retouches sont là à la réouverture", D.images[n].pixels[0] == 0.0, D.images[n].pixels[0])

# ---- 6. changer la cadence : dessins d'avant le début, dessin au curseur, couleurs
sc = projet(480, 270); C = bpy.context
def dessins(F):
    g = D.grease_pencils.new("G"); l = g.layers.new("Traits")
    for f in F: d = l.frames.new(f).drawing; d.add_strokes([3]); [setattr(q, "position", (x, f * .01, 0)) for x, q in enumerate(d.strokes[0].points)]
    o = D.objects.new("Dessin", g); scene().collection.objects.link(o); return o
images = lambda o: sorted(f.frame_number for l in o.data.layers for f in l.frames)
o = dessins([-10, -6, -3, 1, 5]); cadence.set_fps(sc, 50); ok("des dessins avant le début : tout passe à 50 images par seconde", images(o) == [-20, -12, -6, 2, 10] and sc.render.fps == 50, (images(o), sc.render.fps))
cadence.set_fps(sc, 25); ok("et revient à 25", images(o) == [-10, -6, -3, 1, 5], images(o)); D.objects.remove(o)
o = dessins([10, 20, 30]); o["ak_calque"] = True; i = fx.add(C, o, "turn"); encres.ink(o.data, {10: 2}); cadence.set_fps(sc, 50)
ok("le curseur garde son premier et son dernier dessin", (o[fx_pile.prop(i, "a")], o[fx_pile.prop(i, "b")]) == (20.0, 60.0), (o[fx_pile.prop(i, "a")], o[fx_pile.prop(i, "b")]))
ok("la couleur du dessin le suit", encres.inks(o.data) == {20: 2}, encres.inks(o.data))
