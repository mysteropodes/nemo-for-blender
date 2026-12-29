"""Fabrique les compos d'essai des images, dégradés, masques et effets : blender -b --python banc_effets.py -- <projet.blend à écrire> [largeur] [compo,compo]
Une compo par sujet, dessinée par le kit puis par le moteur, et comparée (compare.py)."""
import importlib
import os
import sys
import numpy as np
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import banc_limites
import banc_suite
KIT = next(k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit")
comp, fx, mattes, footage, layers = (importlib.import_module(f"{KIT}.{n}") for n in ("comp", "fx", "mattes", "footage", "layers"))
C, D, N = bpy.context, bpy.data, bpy.ops.nemo_kit
IMAGES = 100
ARGS = sys.argv[sys.argv.index("--") + 1:]
L = int(ARGS[1]) if len(ARGS) > 1 else 1920
H = L * 9 // 16
U = L / 1920                                            # les réglages sont pensés pour une compo de 1920 pixels de large


def compo(nom, fond=(.03, .03, .05)):
    s = D.scenes.new(nom)
    comp.setup(s, L, H, 25, IMAGES / 25, fond, "2D")
    C.window.scene = s
    s.frame_start, s.frame_end = 1, IMAGES
    return s


def cles(o, chemin, a, b):
    for f, v in ((1, a), (IMAGES, b)):
        if chemin.startswith("["):
            o[chemin[2:-2]] = v
        else:
            setattr(o, chemin, v)
        o.keyframe_insert(chemin, frame=f)


def pose(o, x, y, taille=1.0, tourne=0.0, bout=None):
    """x et y en fraction de la demi-hauteur de l'image"""
    k = H / 200
    o.location.x, o.location.y, o.rotation_euler.z = x * k, y * k, tourne
    o.scale = (taille * U, taille * U, 1)
    if bout:
        z = o.location.z
        cles(o, "location", (x * k, y * k, z), (bout[0] * k, bout[1] * k, z))
    return o


def calque(sorte, couleur, *place, mode="NORMAL", **q):
    N.add_layer(kind=sorte, color=couleur)
    o = pose(C.object, *place, **q)
    if mode != "NORMAL":
        for x in C.scene.objects:
            x.select_set(x == o)
        N.set_mode(mode=mode)
    return o


def effet(o, sorte, **v):
    i = fx.add(C, o, sorte)
    i = i if isinstance(i, int) else fx.stack(o)[-1][0]
    for k, x in v.items():
        nom = f"fx{i}_{k}"
        if isinstance(x, list):                         # deux valeurs : une clé à chaque bout
            cles(o, f'["{nom}"]', *map(float, x))
        else:
            o[nom] = x if isinstance(x, tuple) else float(x)
    o.update_tag()
    return i


def photo():
    """Une image faite de rien : des bandes, un rond, des bords qui s'effacent"""
    i = D.images.new("Photo", 640, 400, alpha=True)
    y, x = np.mgrid[0:400, 0:640]
    p = np.empty((400, 640, 4), np.float32)
    p[..., 0], p[..., 1], p[..., 2] = x / 640, y / 400, .5 + .5 * np.sin(x / 23) * np.cos(y / 31)
    rond = np.hypot(x - 420, y - 230)
    p[rond < 90, :3] = (.95, .85, .2)
    p[..., 3] = np.clip(np.minimum(np.minimum(x, 639 - x), np.minimum(y, 399 - y)) / 40, 0, 1)
    i.pixels.foreach_set(p.ravel())
    i.pack()
    return i


IMAGE = photo()


def image(*place, mode="NORMAL", **q):
    m, _t = footage.image_material("Photo", IMAGE)
    o = layers.add_layer(C, D.objects.new("Photo", layers.plane_mesh("Photo", 6.4, 4.0)), m)
    C.view_layer.objects.active = o
    pose(o, *place, **q)
    if mode != "NORMAL":
        for x in C.scene.objects:
            x.select_set(x == o)
        N.set_mode(mode=mode)
    return o


# ---------------------------------------------------------------- les compos
def halos():
    compo("a_halos", (.25, .28, .33))
    effet(calque("RECT", (.9, .3, .1), -1.2, .45, .8), "blur", rayon=[10 * U, 80 * U])
    effet(calque("ELLIPSE", (.1, .6, .9), 0, .45, .7), "shadow", lissage=60 * U, distance=40 * U, opacite=80)
    effet(calque("RECT", (.95, .9, .8), 1.2, .45, .6), "glow", rayon=90 * U, force=100, couleur=(1, .4, .1, 1))
    o = calque("ELLIPSE", (.4, .9, .3), -1.2, -.45, .7, mode="SCREEN")
    effet(o, "shadow", lissage=30 * U, distance=25 * U)
    o = calque("TEXT", (.95, .95, .95), 0, -.45, 1.3)
    effet(o, "shadow", lissage=16 * U, distance=12 * U)
    o = calque("RECT", (.6, .2, .9), 1.2, -.45, .6, tourne=.4)
    effet(o, "shadow", lissage=40 * U, distance=30 * U)
    effet(o, "blur", rayon=24 * U)


def images():
    compo("b_images")
    image(-1, .4, 1.0, bout=(-.8, .5))
    image(.3, .5, .5, tourne=.5)
    image(1.3, .4, .22)
    calque("RECT", (.2, .5, .3), 0, -.5, 1.5)
    image(-.6, -.5, .8, mode="MULTIPLY")
    image(.7, -.45, 1.0, mode="SCREEN")["ak_opacite"] = 60.0


def degrades():
    compo("c_degrades")
    calque("GRADIENT", (.2, .4, .9), 0, 0, 1)
    effet(calque("RECT", (1, 1, 1), -1.1, .4, .8), "ramp", angle=[0, 120])
    effet(calque("ELLIPSE", (1, 1, 1), 0, .4, .8), "ramp", angle=45, melange=30)
    effet(calque("RECT", (1, 1, 1), 1.1, .4, .7, tourne=.3), "quatre")
    o = calque("ELLIPSE", (1, 1, 1), -.9, -.5, .7)
    effet(o, "ramp", angle=90)
    effet(o, "blur", rayon=40 * U)
    effet(calque("RECT", (.9, .6, .1), .2, -.5, .7), "wipe", fin=[20, 80], doux=30)
    effet(calque("RECT", (.9, .9, .9), 1.2, -.5, .6), "damier")


def masques():
    compo("d_masques", (.1, .12, .15))
    calque("RECT", (.3, .3, .35), 0, 0, 3)

    def cache(o, x, **q):
        dit = mattes.give(C, o, x, **q)
        if dit:
            raise SystemExit(f"ECHEC {dit}")
    o, x = calque("RECT", (.9, .3, .2), -1.2, .45, .8), calque("ELLIPSE", (1, 1, 1), -1.0, .5, .6)
    cache(o, x)
    o, x = calque("RECT", (.2, .7, .4), 0, .45, .8), calque("ELLIPSE", (1, 1, 1), .1, .45, .5)
    cache(o, x, invert=True)
    o, x, y = image(1.2, .45, 1.1), calque("ELLIPSE", (1, 1, 1), 1.0, .5, .55), calque("RECT", (1, 1, 1), 1.4, .4, .4)
    cache(o, x)
    cache(o, y, op="ADD")
    o, x = calque("RECT", (.9, .8, .2), -1.2, -.45, .9), image(-1.2, -.45, .9)
    cache(o, x)
    o, x = calque("RECT", (.4, .8, .9), 0, -.45, .9), calque("GRADIENT", (1, 1, 1), 0, -.45, .35)
    cache(o, x, mode="LUMA")
    o, x, y = calque("ELLIPSE", (.8, .4, .9), 1.2, -.45, .8, mode="SCREEN"), calque("RECT", (1, 1, 1), 1.2, -.45, .6), calque("ELLIPSE", (1, 1, 1), 1.3, -.4, .35)
    cache(o, x, dessin=True, op="ADD")
    cache(o, y, dessin=True, op="SUB")
    effet(o, "shadow", lissage=30 * U, distance=30 * U)


def couleurs():
    compo("e_couleurs")
    P = [(x, y) for y in (.6, 0, -.6) for x in (-1.3, -.45, .45, 1.3)]
    F = [("fill", dict(couleur=(.1, .8, .3, 1), opacite=50)), ("invert", {}), ("tint", dict(noir=(.2, 0, .3, 1), blanc=(1, .9, .6, 1))), ("hue", dict(teinte=[0, 180], sat=-20, lum=10)),
         ("bright", dict(lum=20, con=40)), ("levels", dict(ib=30, iw=200, gamma=1.4)), ("expo", dict(expo=.8)), ("tri", {}), ("postcol", dict(niveaux=4)), ("seuil", {}), ("bw", {}), ("vib", {})]
    for n, ((x, y), (k, v)) in enumerate(zip(P, F)):
        o = image(x, y, .6)
        effet(o, k, **v)
        effet(calque("ELLIPSE", (.8, .35, .2), x + .3, y - .1, .2), k, **v)


def contours():
    compo("f_contours", (.8, .8, .78))
    effet(calque("RECT", (.9, .3, .1), -1.2, .45, .8), "stroke", couleur=(.05, .05, .1, 1), largeur=20 * U)
    effet(calque("ELLIPSE", (.2, .5, .9), 0, .45, .8), "trim", fin=[10, 90])
    o = calque("ELLIPSE", (.2, .5, .9), 1.2, .45, .7)
    effet(o, "stroke", couleur=(.1, .1, .1, 1), largeur=16 * U, fond=0)
    effet(o, "trim", fin=[5, 95])
    o = calque("RECT", (.3, .8, .5), -1.2, -.45, .7)
    effet(o, "stroke", couleur=(1, 1, 1, 1), largeur=14 * U)
    effet(o, "shadow", lissage=40 * U, distance=20 * U)
    effet(calque("RECT", (.8, .5, .9), 0, -.45, .7), "wave", hauteur=[5, 40])
    o = calque("ELLIPSE", (.95, .7, .2), 1.2, -.45, .6)
    effet(o, "stroke", couleur=(.4, .1, .1, 1), largeur=18 * U)
    effet(o, "blur", rayon=30 * U)


def photos_floues():
    compo("g_photos_floues")
    effet(image(-.9, .4, .8), "blur", rayon=[0, 40])
    effet(image(.6, .4, .8, tourne=.3), "blur", rayon=12)
    o = image(-.7, -.5, .7)
    effet(o, "tint")
    effet(o, "blur", rayon=20)
    effet(image(.7, -.5, .7, mode="SCREEN"), "blur", rayon=60)


SUITE = *banc_suite.TOUTES, *banc_limites.TOUTES
VOULUES = ARGS[2].split(",") if len(ARGS) > 2 else ()
for f in (halos, images, degrades, masques, couleurs, contours, photos_floues, *SUITE):
    if VOULUES and f.__name__ not in VOULUES:
        continue
    try:
        f(*[sys.modules[__name__]] * (f in SUITE))
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("ECHEC", f.__name__, e, flush=True)
mattes.settle(C.scene)
bpy.ops.wm.save_as_mainfile(filepath=ARGS[0])
