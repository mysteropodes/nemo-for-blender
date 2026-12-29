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


def caches(b):
    """Masques dont le tracé, le bord ou un effet bouge, vidéos comme cache, cache découpé à son tour, opacité tenue par une expression"""
    s, trace, k = b.compo("n_caches", (.1, .12, .15)), _kit(b, "trace"), b.H / 200
    film = b.banc_suite.mire(b)[0]
    b.calque("RECT", (.3, .3, .35), 0, 0, 3)

    def masque(o, sorte, *place, dessin=True, **q):
        x = b.calque(sorte, (1, 1, 1), *place) if isinstance(sorte, str) else sorte
        dit = b.mattes.give(b.C, o, x, dessin=dessin, **q)
        if dit:
            raise RuntimeError(dit)
        return x

    def tracer(x, d):
        """Le tracé passe d'une forme à une autre"""
        trace.key(x, 1)
        for i, p in enumerate(x.data.splines[0].bezier_points):
            v = d[i % len(d)] * k / x.scale.x if x.scale.x else 0
            for h in (p.co, p.handle_left, p.handle_right):
                h.x, h.y = h.x + v, h.y - v / 2
        trace.key(x, b.IMAGES)
    tracer(masque(b.calque("RECT", (.9, .3, .2), -1.25, .5, .7), "ELLIPSE", -1.25, .5, .5), (.2, 0, -.15, .05))
    x = masque(b.image(-.4, .5, .8), "RECT", -.4, .5, .4)
    i = next(r[0] for r in _kit(b, "fx_pile").full(x) if r[1] == "mask")
    x[f"fx{i}_doux"] = 40 * b.U
    b.cles(x, f'["fx{i}_ext"]', 0.0, 40 * b.U)
    tracer(x, (.1, -.05, .05, .15))
    _kit(b, "fx_build").build(x)
    x = b.calque("RECT", (1, 1, 1), .45, .5, .5)
    b.effet(x, "wave", hauteur=[0, 60 * b.U])
    masque(b.calque("RECT", (.2, .7, .4), .45, .5, .8), x, dessin=False)
    x = b.calque("ELLIPSE", (1, 1, 1), 1.3, .5, .6)
    masque(x, "RECT", 1.45, .5, .4, op="SUB")
    masque(b.calque("RECT", (.9, .8, .2), 1.3, .5, .8), x, dessin=False)
    for n, (mode, inverse) in enumerate((("ALPHA", False), ("LUMA", False), ("LUMA", True))):
        masque(b.calque("RECT", (.4, .8, .9), -1.1 + n * .75, -.45, .8), b.banc_suite.filme(b, film, False, -1.1 + n * .75, -.45, .3), dessin=False, mode=mode, invert=inverse)
    x = b.calque("ELLIPSE", (1, 1, 1), 1.3, -.45, .6)
    x["ak_opacite"] = 100.0
    x.driver_add('["ak_opacite"]').driver.expression = "frame"
    masque(b.calque("RECT", (.8, .4, .9), 1.3, -.45, .8), x, dessin=False)
    b.mattes.settle(s)


def _choisis(b, L):
    for x in b.C.scene.objects:
        x.select_set(x in L)
    b.C.view_layer.objects.active = L[0]


def _range(b, L, mode="NORMAL", opacite=100.0, bloc=False):
    avant = set(b.D.collections)
    _choisis(b, L)
    b.N.folder(do="NEW")
    c = next(c for c in b.D.collections if c not in avant)
    k = _kit(b, "precomp").ctl(c)
    k["ak_opacite"] = 100.0 if isinstance(opacite, list) else opacite
    if isinstance(opacite, list):
        b.cles(k, '["ak_opacite"]', *opacite)
    if bloc:
        k["ak_bloc"] = 1
    if mode != "NORMAL":
        _choisis(b, [k])
        b.N.set_mode(mode=mode)
    return c


def blocs(b):
    """Dossiers qui se fondent d'un bloc, l'un dans l'autre, avec leur propre opacité"""
    s = b.compo("o_blocs", (.25, .3, .35))
    b.calque("RECT", (.8, .5, .2), 0, 0, 1.4)
    a, d = b.calque("ELLIPSE", (.9, .2, .2), -1.0, .3, .7), b.calque("RECT", (.2, .3, .9), -.7, .1, .6)
    _range(b, [a, d], "MULTIPLY")
    a, d = b.calque("ELLIPSE", (.2, .9, .3), .2, .3, .7), b.calque("RECT", (.9, .9, .2), .5, .1, .6, mode="SCREEN")
    _range(b, [a, d], opacite=[100.0, 20.0], bloc=True)
    a, d = b.calque("TEXT", (1, 1, 1), 1.1, -.5, .8), b.image(-.6, -.5, .6)
    _range(b, [a, d], "OVERLAY", opacite=70.0, bloc=True)


def reglages(b):
    """Des calques d'effets : un entre deux calques, à demi opaque, et un qui passe sur toute la compo"""
    b.compo("p_reglages", (.05, .06, .1))
    b.image(-.8, .2, .9)
    b.calque("RECT", (.9, .4, .2), .3, .3, .8)
    b.N.add_layer(kind="ADJUST")
    b.effet(b.C.object, "hue", teinte=[0, 180])
    b.effet(b.C.object, "levels", ib=30, iw=200, gamma=1.4)
    b.C.object["ak_opacite"] = 70.0
    b.calque("TEXT", (1, 1, 1), .2, -.4, 1.2)
    b.N.add_layer(kind="ADJUST")
    b.effet(b.C.object, "blur", rayon=[0, 20 * b.U])
    b.effet(b.C.object, "vignette")


def croises(b):
    """Deux calques penchés d'un dossier d'un bloc échangent leur profondeur en route, et un troisième passe devant le dossier"""
    s, k = b.compo("r_croises", (.06, .07, .1)), b.H / 200
    b.calque("RECT", (.16, .2, .3), 0, 0, 5)
    a = _penche(b, b.calque("RECT", (.9, .3, .1), 0, 0, .9), -.7, .1, -.3, (.4, .3), (.1, .2))
    d = _penche(b, b.calque("ELLIPSE", (.2, .7, .9), 0, 0, .9), -.3, .1, .3, (-.3, .2), (.1, -.2))
    b.cles(a, "location", (-.7 * k, .1 * k, .2 * k), (-.4 * k, 0, 1.1 * k))
    b.cles(d, "location", (-.3 * k, .1 * k, 1.1 * k), (-.4 * k, .2 * k, .2 * k))
    _range(b, [a, d], opacite=60.0, bloc=True)
    o = _penche(b, b.calque("TEXT", (1, .95, .8), 0, 0, 1.2), .1, -.1, .4, (0, -.4), (0, .5))
    b.cles(o, "location", (.1 * k, -.1 * k, 1.6 * k), (-.2 * k, 0, 1.6 * k))
    z = s.camera.location.z
    b.cles(s.camera, "location", (-.4 * b.U, 0, z), (.6 * b.U, .2 * b.U, z * .9))


def gardes(b):
    """Des modes qui gardent la transparence du dessous, sur un fond transparent : le calque ne se voit que là où il y a déjà une image"""
    b.compo("s_gardes", (.1, .1, .1)).render.film_transparent = True
    for i, mode in enumerate(("NORMAL", "MULTIPLY", "SCREEN", "OVERLAY")):
        b.calque("ELLIPSE", (.9, .5, .2), -1.2 + .8 * i, .1, .7)
        b.calque("RECT", (.3, .6, .9), -1.0 + .8 * i, -.1, .6, bout=(-1.3 + .8 * i, 0))
        _choisis(b, [b.C.object])
        if mode != "NORMAL":
            b.N.set_mode(mode=mode)
        _kit(b, "garde_dessous").change(b.C.object.active_material, True)


TOUTES = espace, bruits, tordus, caches, blocs, reglages, croises, gardes
