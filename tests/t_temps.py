"""Le temps des vidéos : vitesse, déplacement, remappage, étirement. Chaque image du film a son gris : on lit donc laquelle s'affiche."""
import os, sys, shutil, subprocess; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_valeurs
from bl_ext.user_default.nemo_kit import remap, footage
import numpy as np
F = OUT + "/film.mp4"
subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=320x180:r=50:d=1.2,format=yuv420p,geq=lum='20+N*3.5':cb=128:cr=128", "-crf", "4", F], check=True)
act = lambda: bpy.context.view_layer.objects.active
def lu(f, o=None):
    """Numéro de l'image affichée à l'image f de la compo"""
    s = S(); s.frame_set(f); r = s.render; r.resolution_percentage = 10; r.filepath = OUT + "/v.png"; bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(r.filepath); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); p = p.reshape(108, 192, 4)
    return round((p[R.get("y", 54), R.get("x", 96), 0] * 255 / 255 * 219 + 16 - 20) / 3.5)
pres = lambda a, b, e=1: all(abs(x - y) <= e for x, y in zip(a, b))
def imp():
    with vue(): bpy.ops.nemo_kit.import_footage(filepath=F, files=[{"name": "film.mp4"}], directory=OUT + "/")
def op(name, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, name)(**k)
    return f
def vals(L): return [lu(f) for f in L]
def dit(n, L, W, e=1):
    def f(): v = vals(L); ok(n, pres(v, W, e), (v, W))
    return f
fc = lambda o=None: next(iter(T.curves_for(o or act(), remap.PATH)), None)
Q = [esc, lambda: (S().frame_set(1), imp()), lambda: R.update(a=act()), lambda: ok("50 i/s lues, 60 images", (act()["ak_fps"], act()["ak_n"]) == (50.0, 60), (act()["ak_fps"], act()["ak_n"])),
  lambda: ok("la barre dure 1,2 s", T.span_of(act(), S()) == (1, 30), T.span_of(act(), S())), dit("vraie vitesse dans une compo à 25", (1, 11, 21, 30), (0, 20, 40, 58)),
  lambda: (T.move_span(act(), 10, True), T.refresh_visibility(S())), dit("déplacer le calque décale la vidéo", (11, 21, 40), (0, 20, 58)), lambda: (T.move_span(act(), -10, False), T.move_span(act(), 10, False)), dit("glisser sans les clés garde le contenu", (21,), (20,)),
  lambda: T.move_span(act(), -10, True), op("time", do="REMAP"), lambda: ok("remappage : deux clés, 0 et 1,2 s", [(k.co.x, round(k.co.y, 2)) for k in fc().keyframe_points] == [(1, 0), (31, 1.2)], [(k.co.x, round(k.co.y, 2)) for k in fc().keyframe_points]),
  lambda: ok("ligne dans la timeline", remap.PATH in T.shown(act()) and tl_valeurs.name_of(remap.PATH) == "Remappage temporel" and tl_valeurs.value_cells(act(), remap.PATH)[0][1].endswith(" s"), tl_valeurs.value_cells(act(), remap.PATH)), dit("rien ne change à l'image", (1, 11, 21), (0, 20, 40)), shot("remap"),
  lambda: setattr(fc().keyframe_points[1], "co", (16, 1.2)), dit("clé rapprochée : deux fois plus vite", (1, 6, 11), (0, 20, 40)),
  op("time", do="REMAP"), lambda: ok("un deuxième clic le coupe", "ak_remap" not in act() and fc() is None), dit("et rend la lecture normale", (11,), (20,)),
  op("time", do="REVERSE"), dit("à l'envers", (1, 11, 30), (58, 38, 0), 2), op("time", do="REVERSE"), dit("deux fois à l'envers : à l'endroit", (1, 11, 30), (0, 20, 58), 2), op("time", do="REMAP"),
  lambda: S().frame_set(11), op("time", do="FREEZE"), dit("image figée", (1, 11, 28), (20, 20, 20)), op("time", do="REMAP"),
  op("stretch", k=200), lambda: ok("étiré : barre doublée", T.span_of(act(), S()) == (1, 60), T.span_of(act(), S())), dit("deux fois plus lent", (1, 21, 41), (0, 20, 40)), op("stretch", k=50),
  # copie : deux moments du même film à la fois
  lambda: S().frame_set(1), op("duplicate"), lambda: ok("copie", act() != R["a"]), lambda: (setattr(act(), "scale", (.4, .4, 1)), setattr(R["a"], "scale", (6, 6, 1)), setattr(act(), "scale", (1, 1, 1)), T.move_span(act(), -10, True), T.set_span(act(), 1, 60), T.refresh_visibility(S())),
  dit("la copie lit un autre moment", (11,), (40,)), lambda: R.update(x=20), dit("sans toucher à l'original", (11,), (20,)), lambda: R.update(x=96), dit("ni à la copie, dans l'autre ordre", (12, 11), (42, 40)),
  lambda: bpy.data.objects.remove(act()), lambda: T.pick(bpy.context, [R["a"]]),
  # masque
  op("add_layer", kind="ELLIPSE"), lambda: (R["a"].select_set(True), act().select_set(True)), op("matte"), dit("dans un masque aussi", (11,), (20,)), lambda: (T.pick(bpy.context, [act()]), op("time", do="REMAP")()), lambda: ok("remappage depuis le masque : sur la vidéo", "ak_remap" in R["a"]),
  lambda: setattr(fc(R["a"]).keyframe_points[1], "co", (16, 1.2)), dit("le masque suit", (6, 11), (20, 40)), rien]
def commence():
    S().frame_end = 100
deroule([commence] + Q, .15)
