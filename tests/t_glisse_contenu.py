"""Faire défiler la vidéo sous un calque coupé : l'entrée et la sortie restent, l'image change, seules les clés choisies suivent"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from ecran import *
from bl_ext.user_default.nemo_kit import footage, gestes_glisse as GG, remap

R = {}
C = bpy.context


def suite():
    """Quarante images numérotées"""
    d = OUT + "/glisse"
    os.makedirs(d, exist_ok=True)
    for f in range(1, 41):
        im = bpy.data.images.new("t", 16, 16)
        im.pixels.foreach_set(np.full(16 * 16 * 4, f / 40, np.float32))
        im.filepath_raw, im.file_format = f"{d}/g_{f:03d}.png", "PNG"
        im.save()
        bpy.data.images.remove(im)
    return d + "/g_001.png"


def monde():
    S().frame_end = 100
    S().frame_set(0)
    with vue():
        v = footage.add_image(C, suite(), True)
        v.name = "Suite"
        remap.bind(v, S())
        remap.fit(v, S())
        remap.place(v, 10)
        T.give_span(v, S())
        T.set_span(v, 20, 35)
        for f, x in ((22, 0), (30, 2)):
            v.location.x = x
            v.keyframe_insert("location", index=0, frame=f)
        bpy.ops.nemo_kit.add_layer(kind="RECT")
        C.object.name = "Forme"
        T.pick(C, [v])
        T.drop_keys(C)                                  # Blender choisit les clés qu'il vient de poser
        bpy.ops.nemo_kit.tool(tool="SELECT")
    v["ak_montre"] = ""


def barre(n, f):
    """Le point de la barre de ce calque, à cette image"""
    r = G("DOPESHEET_EDITOR", "WINDOW")
    return r.x + T.x_of(r, f + .5), ligne(n)[1]


def glisse(n, depart, d, fin="LEFTMOUSE"):
    def note():
        with vue():
            R.update(p=barre(n, depart), u=(barre(n, depart + d)[0] - barre(n, depart)[0]), avant=etat())
        ev(*R["p"])
    a = lambda k: (R["p"][0] + R["u"] * k, R["p"][1])
    return [note, rien, lambda: ev(*R["p"], "LEFTMOUSE", "PRESS"), *[lambda k=k: ev(*a(k)) for k in (.4, .8, 1, 1)], rien,
            lambda: ev(*a(1), fin, "PRESS" if fin == "ESC" else "RELEASE"), rien, *([lambda: ev(*a(1), "LEFTMOUSE", "RELEASE")] if fin == "ESC" else []), rien, rien]


def etat():
    v = O("Suite")
    return T.span_of(v, S()), round(v["ak_start"]), sorted({round(k.co.x) for fc in T.all_curves([v]) for k in fc.keyframe_points})


def verifie(nom, d, cles):
    def f():
        s, a, _k = R["avant"]
        ok(nom, etat() == (s, a + d, cles), (R["avant"], etat()))
    return f


def outil(k):
    def f():
        with vue():
            bpy.ops.nemo_kit.tool(tool=k)
    return f


def choisit(f):
    def g():
        for fc in T.all_curves([O("Suite")]):
            for k in fc.keyframe_points:
                k.select_control_point = abs(k.co.x - f) < .5
    return g



# le calcul des butées, sans souris
ok("la vidéo couvre toujours la barre", [GG.limit((10, 49), (20, 35), d) for d in (-99, -5, 4, 99)] == [-14, -5, 4, 10])
ok("une vidéo déjà trop courte glisse librement", GG.limit((22, 30), (20, 35), 40) == 40 and GG.limit(None, (0, 9), 3) == 3)
deroule([esc, monde, rien, rien, rien, lambda: ok("ce qui est coupé, avant et après", GG.hidden(O("Suite"), S()) == [(10, 19), (36, 49)], GG.hidden(O("Suite"), S())),
         lambda: ok("rien de coupé sur une forme", GG.hidden(O("Forme"), S()) == []), shot("coupee"),
         *glisse("Suite", 42, -6), verifie("tirer la partie pâle : la vidéo glisse, la barre et les clés restent", -6, [22, 30]), shot("glissee"),
         *glisse("Suite", 38, 5, "ESC"), verifie("Échap : comme avant", 0, [22, 30]),
         outil("ANCHOR"), choisit(30), rien, *glisse("Suite", 26, 4), verifie("outil Y sur la barre : la clé choisie suit, l'autre non", 4, [22, 34]),
         *glisse("Suite", 26, 60), lambda: ok("on ne découvre jamais de vide", GG.lane(O("Suite"), S())[0] == 20 and etat()[0] == (20, 35), etat()),
         outil("SELECT"), rien, lambda: T.drop_keys(C), *glisse("Suite", 26, 5), lambda: ok("outil Sélection sur la barre : tout le calque se déplace", etat()[0] == (25, 40) and etat()[1] == R["avant"][1] + 5, (R["avant"], etat())),
         lambda: ok("dessin sans erreur", not skin._error, skin._error)])
