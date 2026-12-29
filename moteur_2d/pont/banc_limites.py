"""La fin de banc_effets.py : ce que le moteur a appris à dessiner ensuite. Calques penchés, caméra en perspective, matières de bruit, images tordues, copies.
b : banc_effets, dont viennent compo(), calque(), effet()…"""
import importlib


def _kit(b, nom):
    return importlib.import_module(f"{b.KIT}.{nom}")


def _penche(b, o, x, y, z, tourne=(0, 0), bouge=(0, 0)):
    """x et y en fraction de la demi-hauteur ; z vers la caméra, en hauteurs d'image ; tourne : autour de X et de Y ; bouge : ce qui s'y ajoute en route"""
    k = b.H / 200
    b.layers.set_3d(b.C.scene, [o], True)
    o.location = x * k, y * k, z * 2 * k
    for f, t in ((1, 0), (b.IMAGES, 1)):
        o.rotation_euler.x, o.rotation_euler.y = tourne[0] + bouge[0] * t, tourne[1] + bouge[1] * t
        o.keyframe_insert("rotation_euler", frame=f)
    return o


def espace(b):
    """Une compo en 3D : calques penchés qui se croisent, caméra qui avance et tourne"""
    s, U = b.compo("k_espace", (.06, .07, .1)), b.U
    b.calque("RECT", (.16, .2, .3), 0, 0, 5)
    _penche(b, b.image(0, 0, 1.2), -.9, .35, .1, (0, .9), (0, -1.6))
    _penche(b, b.calque("RECT", (.9, .3, .1), 0, 0, .9), .1, .5, -.3, (1.0, 0), (-.6, .4))
    _penche(b, b.calque("TEXT", (1, .95, .8), 0, 0, 1.6), .1, -.05, .4, (0, -.7), (0, 1.2))
    o = _penche(b, b.calque("ELLIPSE", (.2, .7, .9), 0, 0, .8), 1.0, .4, .2, (-.8, .3), (.5, .2))
    b.effet(o, "shadow", lissage=40 * U, distance=40 * U, opacite=80)
    o = _penche(b, b.calque("RECT", (.95, .8, .2), 0, 0, .8), 1.0, -.5, 0, (.9, .5), (.3, -.4))
    b.effet(o, "blur", rayon=30 * U)
    o = b.calque("RECT", (.5, .9, .4), 0, 0, 1.0)
    x = b.calque("ELLIPSE", (1, 1, 1), .1, 0, .8)
    b.mattes.give(b.C, o, x, dessin=True, op="ADD")
    b.mattes.settle(s)
    b.C.view_layer.update()
    _penche(b, o, -.9, -.55, .3, (-.9, 0), (.3, .5))
    c = s.camera
    c.rotation_mode = "XYZ"
    z = c.location.z
    b.cles(c, "location", (-.8 * U, 0, z), (1.2 * U, .4 * U, z * .8))
    b.cles(c, "rotation_euler", (0, 0, 0), (0, .06, .05))


def bruits(b):
    """Ce qui se tire au hasard ou se calcule loin de chaque point, sur des aplats et des photos"""
    U = b.U
    b.compo("l_bruits", (.04, .05, .07))
    for i, (sorte, regle) in enumerate((("fractal", {}), ("caustic", {}), ("hatch", {}), ("cells", {}), ("brule", {}), ("bolt", {}))):
        b.effet(b.calque("RECT", (.3, .5, .8), -1.4 + .56 * i, .55, .5), sorte, **regle)
    for i, sorte in enumerate(("dblur", "rblur", "curves", "glitch", "haze", "relief")):
        b.effet(b.image(-1.4 + .56 * i, 0, .34), sorte)
    b.effet(b.calque("RECT", (.8, .6, .3), -1.1, -.55, .8), "grain")
    b.effet(b.calque("RECT", (.8, .3, .4), -.35, -.55, .8), "rough")
    b.effet(b.image(.45, -.55, .5), "blocks", fin=[0, 100])
    b.effet(b.image(1.25, -.55, .5), "blur", rayon=30 * U)


def tordus(b):
    """Images tordues, plis, miroirs et copies"""
    b.compo("m_tordus", (.05, .05, .09))
    for i, sorte in enumerate(("wave", "twirl", "bend", "bulge", "warp")):
        b.effet(b.image(-1.3 + .65 * i, .5, .4, bout=(-1.25 + .65 * i, .45)), sorte)
    b.effet(b.calque("RECT", (.9, .6, .2), -1.2, -.45, .6), "kaleido")
    b.effet(b.image(-.45, -.45, .5), "mirror")
    b.effet(b.image(.4, -.45, .4), "tile")
    b.effet(b.image(1.2, -.45, .18), "cloneur")


TOUTES = espace, bruits, tordus
