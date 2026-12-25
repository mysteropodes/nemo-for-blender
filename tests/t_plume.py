"""La plume et l'animation du tracé, à la souris."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import masques, pen, tl_places, trace, tools, fx, footage
from bpy_extras.view3d_utils import location_3d_to_region_2d
R = {}
act = lambda: bpy.context.view_layer.objects.active
forme = lambda: (masques.chosen(act())[1] or type("q", (), {"obj": act()})).obj      # le masque choisi d'une image, sinon le calque lui-même
P = lambda s=0: pen.read(forme().data)[s]
def ecr(x, y):
    g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, ((x - 960) / 100, (540 - y) / 100, 0)); return g.x + q.x, g.y + q.y
def pt(x, y, **m): return geste(lambda: [lambda: ev(*ecr(x, y), **m), rien, lambda: clic(*ecr(x, y), **m), rien])
def gl(x0, y0, x1, y1, fin=True, **m): return geste(lambda: (lambda a, b: tire(*a, b[0] - a[0], b[1] - a[1], fin, **m))(ecr(x0, y0), ecr(x1, y1)))
def outil(k):
    def f():
        with vue(): bpy.ops.nemo_kit.tool(tool=k)
    return f
def vide(): [o.select_set(False) for o in S().objects]
def a(f): return lambda: S().frame_set(f)
px = lambda v: (round(v.x * 100 + 960), round(540 - v.y * 100))
proche = lambda u, v, e=4: abs(u[0] - v[0]) <= e and abs(u[1] - v[1]) <= e
n = lambda: [len(q["pts"]) for q in pen.read(act().data)]
Q = [esc, rien, vide, lambda: touche("G"), rien, rien, lambda: ok("G prend la plume", tools.current(bpy.context) == "PEN", tools.current(bpy.context)),
  pt(500, 300), pt(900, 300), lambda: ok("deux clics : deux points d'angle", n() == [2] and proche(px(P()["pts"][1][0]), (900, 300)) and not P()["pts"][1][3], (n(), px(P()["pts"][1][0]))),
  gl(900, 700, 700, 700, False), shot("courbe"), geste(lambda: [lambda: ev(*ecr(700, 700), "LEFTMOUSE", "RELEASE"), rien]), lambda: ok("glisser : une courbe", P()["pts"][2][3] and proche(px(P()["pts"][2][2]), (700, 700)) and proche(px(P()["pts"][2][1]), (1100, 700)), [px(v) for v in P()["pts"][2][:3]]),
  geste(lambda: [lambda: ev(*ecr(520, 640)), rien, rien]), shot("elastique"), geste(lambda: [lambda: ev(*ecr(500, 300)), rien, rien]), shot("ferme"), pt(500, 300), lambda: ok("clic sur le premier point : forme fermée", P()["closed"] and n() == [3], (P()["closed"], n())), shot("fermee"),
  pt(700, 300), lambda: ok("clic sur le tracé : un point de plus", n() == [4] and proche(px(P()["pts"][1][0]), (700, 300)), n()),
  gl(700, 300, 700, 200), lambda: ok("un point se déplace", proche(px(P()["pts"][1][0]), (700, 200)), px(P()["pts"][1][0])),
  pt(700, 200, alt=True), lambda: ok("Alt+clic : l'angle devient courbe", P()["pts"][1][3] and (P()["pts"][1][2] - P()["pts"][1][0]).length > .3), shot("lisse"),
  geste(lambda: (lambda h: tire(*ecr(*h), 0, 60))(px(P()["pts"][1][2]))), lambda: ok("une poignée se tire, l'autre suit", abs((P()["pts"][1][1] - P()["pts"][1][0]).normalized().dot((P()["pts"][1][2] - P()["pts"][1][0]).normalized()) + 1) < .001 and abs(P()["pts"][1][2].y - P()["pts"][1][0].y) > .2),
  geste(lambda: (lambda h: tire(*ecr(*h), 40, -80, alt=True))(px(P()["pts"][1][2]))), lambda: ok("Alt : une seule poignée", (P()["pts"][1][1] - P()["pts"][1][0]).normalized().dot((P()["pts"][1][2] - P()["pts"][1][0]).normalized()) > -.99),
  pt(700, 200, oskey=True), lambda: ok("Cmd+clic : point supprimé", n() == [3], n()), lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z le ramène", n() == [4], n()),
  pt(900, 300), lambda: touche("BACK_SPACE"), rien, lambda: ok("Suppr : le point choisi, pas le calque", act() is not None and n() == [3], n()),
  pt(1300, 300), pt(1500, 300), pt(1400, 500), pt(1300, 300), lambda: ok("deuxième tracé dans le même calque", n()[1:] == [3] and all(q["closed"] for q in pen.read(act().data)), n()),
  lambda: touche("V"), rien, rien, lambda: ok("V : sélection, la forme reste", tools.current(bpy.context) == "SELECT" and act().name.startswith("Forme"), act().name), shot("finie"),
  geste(lambda: [lambda: ev(*ecr(1400, 350)), lambda: ev(*ecr(1400, 350), "LEFTMOUSE", "DOUBLE_CLICK") if False else clic(*ecr(1400, 350)), lambda: clic(*ecr(1400, 350)), rien, rien]),
  vide, outil("PEN"), rien, pt(300, 850), pt(600, 950), pt(900, 850), lambda: touche("V"), rien, rien, lambda: ok("tracé ouvert : un contour le rend visible", [s[1] for s in fx.stack(act())] == ["stroke"] and not P()["closed"], fx.stack(act())), shot("ouvert"),
  outil("PEN"), rien, pt(900, 850), pt(1200, 950), lambda: ok("un tracé ouvert se reprend par son bout", n() == [4], n()), lambda: touche("RET"), rien, lambda: ok("Entrée : fini, rien de choisi", not pen.cur["o"] and not bpy.context.selected_objects), pt(1500, 900), pt(1600, 900), pt(1600, 1000), pt(1500, 900), lambda: ok("puis un nouveau calque", n() == [3] and len([o for o in S().objects if o.type == "CURVE" and "ak_trace" in o]) >= 3, n()),
  # le tracé s'anime
  lambda: R.update(o=act()), a(0), lambda: touche("M"), rien, lambda: ok("M : ligne Tracé dans la timeline", trace.PATH in T.shown(act()), T.shown(act())), geste(lambda: [lambda: col(act().name, 47 if False else tl_places.WATCH, trace.PATH), rien]), lambda: ok("chronomètre : première clé", trace.animated(act()) and len(trace.curve(act()).keyframe_points) == 1),
  a(20), rien, gl(1600, 1000, 1700, 1040), rien, lambda: ok("bouger un point pose une clé", len(trace.curve(act()).keyframe_points) == 2, len(trace.curve(act()).keyframe_points)), shot("trace"),
  a(10), rien, lambda: ok("à mi-chemin, la forme est entre les deux", 1605 < px(P()["pts"][2][0])[0] < 1695, px(P()["pts"][2][0])), a(0), rien, lambda: ok("au début, la première forme", proche(px(P()["pts"][2][0]), (1600, 1000)), px(P()["pts"][2][0])),
  a(20), rien, pt(1650, 900 + 0) if False else rien, a(30), rien, gl(1500, 900, 1450, 800), a(25), rien, lambda: ok("trois poses", len(trace.poses(act())) == 3 and 1452 < px(P()["pts"][0][0])[0] < 1498, px(P()["pts"][0][0])),
  # masque sur une image
  outil("SELECT"), vide, lambda: R.update(img=image()), rien, lambda: touche("G"), rien, pt(700, 350), pt(1200, 400), pt(1000, 800), shot("masque_en_cours"), pt(700, 350), rien, lambda: ok("plume sur une image : masque à la fermeture, l'image reste choisie", act() == R["img"] and R["img"].ak_visible and masques.chosen(act())[1] is not None and forme().name.endswith("Masque 1"), (act().name, forme().name)), shot("masque"),
  gl(1200, 400, 1400, 300), lambda: ok("le masque se retouche aussitôt", proche(px(P()["pts"][1][0]), (1400, 300)), px(P()["pts"][1][0])), shot("masque2"),
  outil("SELECT"), vide, lambda: R.update(k=len(S().objects)), outil("PEN"), rien, pt(500, 500), lambda: touche("V"), rien, rien, lambda: ok("un seul point : rien n'est laissé", len(S().objects) == R["k"], (len(S().objects), R["k"]))]
def image():
    import numpy as np
    im = bpy.data.images.new("photo", 1600, 900); p = np.ones((900, 1600, 4), np.float32); p[..., 0] = np.linspace(0, 1, 1600); p[..., 1] = np.linspace(0, 1, 900)[:, None]; im.pixels.foreach_set(p.ravel()); im.filepath_raw = OUT + "/photo.png"; im.file_format = "PNG"; im.save()
    with vue(): bpy.ops.nemo_kit.import_footage(filepath=OUT + "/photo.png", files=[{"name": "photo.png"}], directory=OUT + "/")
    return act()
deroule(Q, .08)
