"""La suite de banc_effets.py : masques à bord doux, flou de mouvement, vidéos et suites d'images. b : ce module-là, dont viennent compo(), calque(), effet()…"""
import importlib
import os
import subprocess


def _kit(b, nom):
    return importlib.import_module(f"{b.KIT}.{nom}")


def bords_doux(b):
    """Le « Contour progressif » des masques, égal partout ou réglé point par point, et celui de l'effet Masque"""
    U = b.U

    def masque(o, sorte, *place, doux=None, bouts=None, etend=None, op="ADD"):
        x = b.calque(sorte, (1, 1, 1), *place)
        for sp in x.data.splines if bouts else ():
            for p, v in zip(sp.bezier_points, bouts):
                p.tilt = v * U / 1000
        dit = b.mattes.give(b.C, o, x, dessin=True, op=op)
        if dit:
            raise RuntimeError(dit)
        i = next(r[0] for r in _kit(b, "fx_pile").full(x) if r[1] == "mask")
        if isinstance(doux, list):
            b.cles(x, f'["fx{i}_doux"]', *(v * U for v in doux))
        elif doux is not None:
            x[f"fx{i}_doux"] = doux * U
        if etend is not None:
            x[f"fx{i}_ext"] = etend * U
        _kit(b, "masques").sync(b.C.scene)
        _kit(b, "fx_build").build(x)
    b.compo("h_bords_doux", (.1, .12, .15))
    b.calque("RECT", (.3, .3, .35), 0, 0, 3)
    masque(b.calque("RECT", (.9, .3, .2), -1.2, .45, .8), "ELLIPSE", -1.1, .5, .6, doux=60)
    masque(b.calque("RECT", (.2, .7, .4), 0, .45, .8), "RECT", 0, .45, .5, doux=0, bouts=(200, 0, -150, 60))
    masque(b.image(1.2, .45, 1.1), "ELLIPSE", 1.2, .45, .6, doux=[5, 150])
    masque(b.calque("RECT", (.9, .8, .2), -1.2, -.45, .8), "ELLIPSE", -1.2, -.45, .5, doux=40, etend=30, op="SUB")
    b.effet(b.calque("ELLIPSE", (.4, .8, .9), 0, -.45, .7), "mask", doux=80 * U)
    o = b.calque("RECT", (.8, .4, .9), 1.2, -.45, .8)
    masque(o, "ELLIPSE", 1.1, -.45, .5, doux=30)
    masque(o, "ELLIPSE", 1.35, -.4, .4, doux=30)
    b.mattes.settle(b.C.scene)                          # sans quoi le kit n'a pas fini d'écrire la matière du deuxième masque


def mouvement(b):
    """Le flou de mouvement ; le deuxième calque n'en a pas et doit rester net"""
    s, k = b.compo("i_mouvement", (.05, .06, .1)), b.H / 200

    def bouge(o, d, a, tourne=0.0, flou=True):
        z = o.location.z
        for f, (x, y), r in ((1, d, 0), (20, a, tourne)):
            o.location, o.rotation_euler.z = (x * k, y * k, z), r
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
        o.ak_flou = flou
        return o
    bouge(b.calque("RECT", (.9, .3, .1), 0, 0, .4), (-1.4, .6), (1.4, .6))
    bouge(b.calque("RECT", (.3, .9, .1), 0, 0, .4), (-1.4, .2), (1.4, .2), flou=False)
    bouge(b.calque("ELLIPSE", (.2, .6, .9), 0, 0, .4, mode="SCREEN"), (-1.4, -.2), (1.4, -.5))
    bouge(b.calque("TEXT", (1, 1, 1), 0, 0, .8), (0, -.6), (.2, -.3), 6)
    o = b.calque("RECT", (.9, .8, .2), 0, 0, .4)
    b.effet(o, "blur", rayon=20 * b.U)
    bouge(o, (1.2, .8), (1.2, -.8))
    s.render.use_motion_blur = True
    _kit(b, "blur").settle(s)


def mire(b):
    """→ une vidéo et une suite d'images d'essai, à côté du projet"""
    dossier = os.path.join(os.path.dirname(os.path.abspath(b.ARGS[0])), "medias")
    os.makedirs(dossier, exist_ok=True)
    film, suite = os.path.join(dossier, "mire.mp4"), os.path.join(dossier, "mire_%04d.png")
    for taille, sortie in (("1920x1080", ["-pix_fmt", "yuv420p", film]), ("960x540", ["-frames:v", "40", suite])):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={taille}:r=25:d=4", *sortie], check=True, stdin=subprocess.DEVNULL)
    return film, suite % 1


def filme(b, chemin, en_suite, *place):
    avant = set(b.C.scene.objects)
    b.footage.add_image(b.C, chemin, en_suite)
    return b.pose(next(o for o in b.C.scene.objects if o not in avant), *place)


def videos(b):
    """Une vidéo telle quelle, floue, teintée au ralenti, et une suite d'images"""
    film, suite = mire(b)
    b.compo("j_videos", (.05, .06, .1))
    filme(b, film, False, -.8, .4, .45)
    b.effet(filme(b, film, False, .8, .4, .4, .2), "blur", rayon=[0, 60])
    o = filme(b, film, False, -.8, -.5, .4)
    o["ak_stretch"] = 200.0
    b.effet(o, "hue", teinte=90)
    filme(b, suite, True, .8, -.5, .4)


TOUTES = bords_doux, mouvement, videos
